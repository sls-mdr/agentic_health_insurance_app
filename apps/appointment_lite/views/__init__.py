"""Pages of the lite shell. Each page has ``render(ctx)``; the async glue is in
``appointment_lite.controller``."""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

import streamlit as st

from appointment_lite.controller import AgentConfig, ChatSession, LiteEngine
from appointment_lite.feedback import FeedbackStore
from appointment_lite.graph import thread_id
from appointment_lite.settings import LiteSettings
from appointment_lite.ui_texts import UiLang, ui
from appointments.models import AppointmentError
from appointments.prompts import Tone


@dataclass
class AppContext:
    settings: LiteSettings
    engine: LiteEngine
    chat: ChatSession
    feedback: FeedbackStore
    lang: UiLang
    person_id: str
    session_id: str
    tone: Tone
    cfg: AgentConfig
    model_ready: bool

    @property
    def thread(self) -> str:
        return thread_id(self.person_id, self.session_id)

    @property
    def who(self) -> dict:
        return {"person_id": self.person_id, "session_id": self.session_id, "cfg": self.cfg}


def format_when(value: datetime | str, lang: UiLang) -> str:
    when = datetime.fromisoformat(value) if isinstance(value, str) else value
    return when.strftime("%d.%m.%Y, %H:%M Uhr" if lang == "de" else "%a %d %b %Y, %H:%M")


logger = logging.getLogger("appointment_lite.ui")


def log_failure(action: str, exc: BaseException) -> None:
    """Log only the action and the error type: messages may hold personal data."""
    logger.error("ui action failed: %s (%s)", action, type(exc).__name__)


def guarded[T](
    lang: UiLang,
    fn: Callable[..., T],
    *args: object,
    on_error: Callable[[], None] | None = None,
    **kwargs: object,
) -> T:
    """Run an engine call for a page; a timeout or DB error shows the localized notice
    and stops this run instead of a traceback. ``on_error`` cleans up first (e.g. closes
    a dialog target so the next run is not stuck).

    AppointmentError is a domain answer (not_owner, already_cancelled, ...), not a
    failure: it is re-raised for the page to show its code.
    """
    try:
        return fn(*args, **kwargs)
    except AppointmentError:
        raise
    except Exception as exc:  # Streamlit's rerun/stop signals are BaseException
        log_failure(getattr(fn, "__name__", "call"), exc)
        if on_error is not None:
            on_error()
        st.error(ui("chat.error", lang))
        st.stop()
        raise  # unreachable: st.stop() raises
