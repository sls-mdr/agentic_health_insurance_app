"""Help: six example sentences per language; a click sends the sentence to the chat."""

import streamlit as st

from appointment_lite.ui_texts import HELP_EXAMPLES, ui
from appointment_lite.views import AppContext
from appointment_lite.views.chat import QUEUED


def _use(sentence: str) -> None:
    st.session_state[QUEUED] = sentence
    st.session_state["nav"] = "chat"  # runs before the nav widget is drawn again


def render(ctx: AppContext) -> None:
    st.title(ui("help.title", ctx.lang))
    st.write(ui("help.intro", ctx.lang))
    for lang in (ctx.lang, *(code for code in HELP_EXAMPLES if code != ctx.lang)):
        st.subheader(ui(f"lang.{lang}", ctx.lang))
        for i, sentence in enumerate(HELP_EXAMPLES[lang]):
            st.button(sentence, key=f"help-{lang}-{i}", on_click=_use, args=(sentence,))
