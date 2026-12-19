"""Streamlit UI of the lite shell. Run: uv run streamlit run apps/appointment_lite/app.py

Needs only OPENROUTER_API_KEY in .env (without it the app starts and shows a hint).
"""

from uuid import uuid4

import streamlit as st

from appointment_lite import controller
from appointment_lite.controller import MODELS, AgentConfig, ChatSession, LiteEngine
from appointment_lite.feedback import FeedbackStore
from appointment_lite.settings import LiteSettings, configure_lite_tracing
from appointment_lite.ui_texts import UI_LANGS, ui
from appointment_lite.views import AppContext, bookings, chat, developer, guarded, memory
from appointment_lite.views import help as help_page

PAGES = {
    "chat": chat.render,
    "memory": memory.render,
    "bookings": bookings.render,
    "help": help_page.render,
    "developer": developer.render,
}
TONES = ("formal", "friendly", "concise")
# shown in its own language, so the label does not change when the UI language changes
LANG_NAMES = {"en": "English", "de": "Deutsch"}


def _restore_option(key: str, options, label_prefix: str, extra: dict | None = None) -> None:
    """Maps a label that the browser sent back (in the old UI language) to its option.

    Streamlit's frontend may return the label it displayed instead of the option. Our labels
    change with the UI language, so after a switch the value can be e.g. "German" instead of
    "de". This runs before the widget is created, where writing session state is allowed.
    """
    ss = st.session_state
    value = ss.get(key)
    if value is None or value in options:
        return
    for option in options:
        labels = {ui(f"{label_prefix}{option}", lang) for lang in UI_LANGS}
        if extra:
            labels.add(extra.get(option))
        if value in labels:
            ss[key] = option
            return
    del ss[key]
CFG_KEY = developer.CFG


@st.cache_resource(show_spinner=False)
def get_engine(db_path: str) -> LiteEngine:
    """One background loop and runtime per database file, shared by all sessions."""
    return LiteEngine(LiteSettings(db_path=db_path))


@st.cache_resource(show_spinner=False)
def get_feedback(db_path: str) -> FeedbackStore:
    return FeedbackStore(db_path)


def engine_for(settings: LiteSettings) -> LiteEngine:
    engine = get_engine(settings.db_path)
    if not engine.alive:  # never wait on a closed loop: start a fresh engine
        get_engine.clear()
        engine = get_engine(settings.db_path)
    return engine


def _new_session() -> None:
    st.session_state["session_id"] = uuid4().hex[:12]


def main() -> None:
    st.set_page_config(page_title="Appointments Hamburg", layout="wide")
    settings = LiteSettings()
    engine = engine_for(settings)
    ss = st.session_state

    if CFG_KEY not in ss:
        model = settings.default_model if settings.default_model in MODELS else MODELS[0]
        ss[CFG_KEY] = AgentConfig(model=model)
    if developer.TRACING not in ss:
        ss[developer.TRACING] = configure_lite_tracing(settings)
    session: ChatSession | None = ss.get("chat_session")
    if session is None or session.engine is not engine:
        ss["chat_session"] = session = ChatSession(
            engine, controller.default_chat_factory(settings)
        )

    _restore_option("ui_lang", UI_LANGS, "lang.", LANG_NAMES)
    _restore_option("tone", TONES, "tone.")
    _restore_option("nav", list(PAGES), "nav.")
    lang = ss.get("ui_lang", "en")
    persons = {p.id: p.display_name for p in guarded(lang, engine.persons)}
    with st.sidebar:
        person_id = st.selectbox(
            ui("side.person", lang),
            list(persons),
            format_func=lambda pid: f"{pid} · {persons[pid]}",
            key="person",
        )
        tone = st.selectbox(
            ui("side.tone", lang), TONES, format_func=lambda t: ui(f"tone.{t}", lang), key="tone"
        )
        lang = st.selectbox(
            ui("side.ui_lang", lang),
            UI_LANGS,
            format_func=LANG_NAMES.__getitem__,
            key="ui_lang",
        )
        page = st.radio(
            ui("side.nav", lang),
            list(PAGES),
            format_func=lambda p: ui(f"nav.{p}", lang),
            key="nav",
        )
        st.button(ui("side.new_chat", lang), on_click=_new_session, key="new_chat")

    # a new person or new developer settings: new session id, so a new thread
    signature = (person_id, ss[CFG_KEY])
    if ss.get("signature") != signature or "session_id" not in ss:
        ss["signature"] = signature
        _new_session()
        # nothing from the old conversation may act in the new one
        for key in (chat.QUEUED, memory.TARGET, bookings.TARGET):
            ss.pop(key, None)

    ctx = AppContext(
        settings=settings,
        engine=engine,
        chat=session,
        feedback=get_feedback(settings.db_path),
        lang=lang,
        person_id=person_id,
        session_id=ss["session_id"],
        tone=tone,
        cfg=ss[CFG_KEY],
        model_ready=controller.model_available(settings),
    )
    PAGES[page](ctx)


main()
