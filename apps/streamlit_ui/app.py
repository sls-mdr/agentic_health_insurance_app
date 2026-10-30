"""Streamlit chat UI. Run: streamlit run apps/streamlit_ui/app.py"""

import streamlit as st

from domain.texts import t
from orchestrator_api.contracts import (
    ChatRequest,
    ChatResponse,
    ConfirmRequest,
    ErrorLine,
    FinalLine,
    StepLine,
)
from streamlit_ui.api_client import ApiClient
from streamlit_ui.views.chat import render_assistant, render_history
from streamlit_ui.views.steps import step_line


def get_client() -> ApiClient:
    import os

    return ApiClient(os.environ.get("API_BASE_URL", "http://localhost:8000"))


def _select_profile(client) -> str:
    profiles = client.list_profiles()
    labels = {p.id: f"{p.display_name} ({p.scenario})" for p in profiles}
    person = st.sidebar.selectbox("Profil", list(labels), format_func=labels.get)
    if st.session_state.get("person") != person:
        st.session_state["person"] = person
        st.session_state["session"] = client.create_session(person)
        st.session_state["history"] = []
    return person


def _consume(lines) -> ChatResponse | None:
    """Show streamed steps in a status box; return the final response."""
    final = None
    with st.status("Anfrage läuft …", expanded=False) as status:
        for line in lines:
            if isinstance(line, StepLine):
                if line.step.status == "info":
                    status.update(label=f"{line.step.label} …")
                st.write(step_line(line.step))
            elif isinstance(line, FinalLine):
                final = line.response
            elif isinstance(line, ErrorLine):
                st.error(line.message)
        status.update(label="Fertig" if final else "Fehler",
                      state="complete" if final else "error")
    return final


def _show_and_store(user_text: str, final: ChatResponse | None) -> None:
    if final is None:
        return
    with st.chat_message("assistant"):
        render_assistant(final)
    st.session_state["history"].append((user_text, final))


def _handle_confirmation(client, person: str) -> None:
    request = st.session_state.pop("confirm_request", None)
    if request is None:
        return
    confirmation_id, decision = request
    label = "Bestätigen" if decision == "approve" else "Ablehnen"
    with st.chat_message("user"):
        st.markdown(label)
    final = _consume(client.stream_confirm(ConfirmRequest(
        session_id=st.session_state["session"].session_id, insured_person_id=person,
        confirmation_id=confirmation_id, decision=decision)))
    _show_and_store(label, final)


def main() -> None:
    st.set_page_config(page_title="KK-Assistent", page_icon="💬")
    st.title("KK-Assistent")
    client = get_client()
    person = _select_profile(client)
    render_history(st.session_state["history"])
    _handle_confirmation(client, person)

    if prompt := st.chat_input("Ihre Frage"):
        with st.chat_message("user"):
            st.markdown(prompt)
        final = _consume(client.stream_chat(ChatRequest(
            session_id=st.session_state["session"].session_id,
            insured_person_id=person, message=prompt)))
        _show_and_store(prompt, final)

    st.caption(t("disclaimer.general"))


if __name__ == "__main__":
    # Look functions up on the importable module so tests can patch get_client.
    import streamlit_ui.app as module

    module.main()
