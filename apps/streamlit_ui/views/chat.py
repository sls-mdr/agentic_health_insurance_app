import streamlit as st

from orchestrator_api.contracts import ChatResponse
from streamlit_ui.views.confirmation import render_confirmation
from streamlit_ui.views.costs import render_details
from streamlit_ui.views.rag_view import render_rag_trace
from streamlit_ui.views.sources import render_sources
from streamlit_ui.views.tool_results import render_tool_results

USER_AVATAR = ":material/person:"
ASSISTANT_AVATAR = ":material/health_and_safety:"


def render_user(text: str, n: int) -> None:
    """The person's own message as a blue bubble (style: theme.py, key user-<n>)."""
    with st.chat_message("user", avatar=USER_AVATAR), st.container(key=f"user-{n}"):
        st.markdown(text)


def render_assistant(response: ChatResponse, n: int) -> None:
    """One answer card: content first, technical details (dark boxes) last."""
    with st.container(key=f"answer-{n}"):
        st.markdown(response.answer)
        render_sources(response.sources)
        render_tool_results(response.tool_results)
        if response.pending_confirmation is not None:
            render_confirmation(response.pending_confirmation)
        render_rag_trace(response.rag_trace, n)
        render_details(response, n)


def render_history(history: list[tuple[str, ChatResponse]]) -> None:
    for n, (user_text, response) in enumerate(history):
        render_user(user_text, n)
        with st.chat_message("assistant", avatar=ASSISTANT_AVATAR):
            render_assistant(response, n)
