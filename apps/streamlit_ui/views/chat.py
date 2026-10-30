import streamlit as st

from orchestrator_api.contracts import ChatResponse
from streamlit_ui.views.confirmation import render_confirmation
from streamlit_ui.views.tool_results import render_tool_results


def render_assistant(response: ChatResponse) -> None:
    st.markdown(response.answer)
    render_tool_results(response.tool_results)
    if response.pending_confirmation is not None:
        render_confirmation(response.pending_confirmation)


def render_history(history: list[tuple[str, ChatResponse]]) -> None:
    for user_text, response in history:
        with st.chat_message("user"):
            st.markdown(user_text)
        with st.chat_message("assistant"):
            render_assistant(response)
