"""Streamlit chat UI. Run: streamlit run apps/streamlit_ui/app.py"""

import streamlit as st

from domain.texts import t
from orchestrator_api.contracts import ChatRequest, ErrorLine, FinalLine, StepLine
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


def main() -> None:
    st.set_page_config(page_title="KK-Assistent", page_icon="💬")
    st.title("KK-Assistent")
    client = get_client()
    person = _select_profile(client)
    render_history(st.session_state["history"])

    if prompt := st.chat_input("Ihre Frage"):
        with st.chat_message("user"):
            st.markdown(prompt)
        final = None
        with st.status("Anfrage läuft …", expanded=False) as status:
            for line in client.stream_chat(ChatRequest(
                    session_id=st.session_state["session"].session_id,
                    insured_person_id=person, message=prompt)):
                if isinstance(line, StepLine):
                    st.write(step_line(line.step))
                elif isinstance(line, FinalLine):
                    final = line.response
                elif isinstance(line, ErrorLine):
                    st.error(line.message)
            status.update(label="Fertig" if final else "Fehler",
                          state="complete" if final else "error")
        if final is not None:
            with st.chat_message("assistant"):
                render_assistant(final)
            st.session_state["history"].append((prompt, final))

    st.caption(t("disclaimer.general"))


if __name__ == "__main__":
    # Look functions up on the importable module so tests can patch get_client.
    import streamlit_ui.app as module

    module.main()
