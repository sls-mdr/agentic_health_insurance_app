"""Pages of the lite shell. Each page has ``render(ctx)``; the async glue is in
``appointment_lite.controller``."""

from dataclasses import dataclass
from datetime import datetime

from appointment_lite.controller import AgentConfig, ChatSession, LiteEngine
from appointment_lite.feedback import FeedbackStore
from appointment_lite.graph import thread_id
from appointment_lite.settings import LiteSettings
from appointment_lite.ui_texts import UiLang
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
