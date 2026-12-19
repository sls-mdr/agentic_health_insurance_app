"""Streamlit chat UI. Run: streamlit run apps/streamlit_ui/app.py"""

import httpx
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
from streamlit_ui import export
from streamlit_ui.api_client import ApiClient
from streamlit_ui.theme import inject_styles
from streamlit_ui.views.chat import (
    ASSISTANT_AVATAR,
    render_assistant,
    render_history,
    render_user,
)
from streamlit_ui.views.costs import render_session_costs
from streamlit_ui.views.help import render_help
from streamlit_ui.views.steps import step_line


def get_client() -> ApiClient:
    import os

    return ApiClient(os.environ.get("API_BASE_URL", "http://localhost:8000"))


def first_name(display_name: str) -> str:
    return display_name.split()[0] if display_name.split() else ""


def _select_profile(client) -> str:
    profiles = client.list_profiles()
    labels = {p.id: f"{p.display_name} ({p.scenario})" for p in profiles}
    person = st.sidebar.selectbox("Profil", list(labels), format_func=labels.get)
    st.session_state["person_name"] = next(p.display_name for p in profiles if p.id == person)
    if st.session_state.get("person") != person:
        try:
            session = client.create_session(person)
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 429:
                raise
            st.error(t("errors.rate_limited"))
            st.stop()
        st.session_state["person"] = person
        st.session_state["session"] = session
        st.session_state["history"] = []
        st.session_state["document_id"] = None
    return person


UPLOAD_ERRORS = {"wrong_type": "validation.wrong_type", "too_large": "validation.too_large",
                 "unreadable": "notice.unreadable", "suspicious_content": "security.injection"}


def _select_document(client, person: str) -> str | None:
    """Sidebar: choose one of the person's notices or upload a PDF/text file."""
    session = st.session_state["session"]
    st.sidebar.divider()
    upload = st.sidebar.file_uploader("Bescheid hochladen (PDF oder Text, max. 5 MB)",
                                      type=["pdf", "txt"], key=f"upload-{session.session_id}")
    if upload is not None and st.session_state.get("uploaded") != upload.file_id:
        st.session_state["uploaded"] = upload.file_id
        result = client.upload_document(session.session_id, person, upload.name,
                                        upload.getvalue(), upload.type or "")
        if isinstance(result, str):
            st.sidebar.error(t(UPLOAD_ERRORS.get(result, "errors.internal")))
        else:
            st.session_state["document_id"] = result.id
    docs = client.list_documents(session.session_id)
    options = [None, *[d.id for d in docs]]
    titles = {d.id: d.title for d in docs}
    current = st.session_state.get("document_id")
    choice = st.sidebar.selectbox(
        "Bescheid auswählen", options,
        index=options.index(current) if current in options else 0,
        format_func=lambda d: "– kein Bescheid –" if d is None else titles.get(d, d))
    st.session_state["document_id"] = choice
    return choice


def _render_export(person: str) -> None:
    history = st.session_state["history"]
    if not history:
        return
    with st.sidebar.expander("Gespräch exportieren"):
        for label, ext, mime, fn in [("JSON", "json", "application/json", export.export_json),
                                     ("Markdown", "md", "text/markdown",
                                      export.export_markdown),
                                     ("CSV (Tool-Ergebnisse)", "csv", "text/csv",
                                      export.export_csv)]:
            st.download_button(label, fn(person, history), export.export_filename(person, ext),
                               mime=mime, key=f"export-{ext}")


def _consume(lines) -> ChatResponse | None:
    """Show streamed steps in a status box; return the final response."""
    final = None
    # technical detail for the course: dark box (key tech-status, style in theme.py)
    with st.container(key="tech-status"), st.status("Anfrage läuft …", expanded=False) as status:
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
    with st.chat_message("assistant", avatar=ASSISTANT_AVATAR):
        render_assistant(final, len(st.session_state["history"]))
    st.session_state["history"].append((user_text, final))


def _handle_confirmation(client, person: str) -> None:
    request = st.session_state.pop("confirm_request", None)
    if request is None:
        return
    confirmation_id, decision, corrections = request
    label = "Bestätigen" if decision == "approve" else "Ablehnen"
    render_user(label, len(st.session_state["history"]))
    final = _consume(client.stream_confirm(ConfirmRequest(
        session_id=st.session_state["session"].session_id, insured_person_id=person,
        confirmation_id=confirmation_id, decision=decision, corrections=corrections)))
    _show_and_store(label, final)


def main() -> None:
    st.set_page_config(page_title="KK-Assistent", page_icon=":material/health_and_safety:")
    # one click shows or hides all TECHNIK boxes; only display changes, history stays
    show_tech = st.sidebar.toggle("Technik anzeigen", value=True, key="show_tech")
    inject_styles(show_tech)
    client = get_client()
    person = _select_profile(client)
    st.title(f"Hallo {first_name(st.session_state['person_name'])}")
    st.caption("Fragen zu Leistungen, Pflege und Bescheiden")
    document_id = _select_document(client, person)
    render_help()
    render_history(st.session_state["history"])
    _handle_confirmation(client, person)

    typed = st.chat_input("Ihre Frage")
    if prompt := typed or st.session_state.pop("queued_message", None):
        render_user(prompt, len(st.session_state["history"]))
        final = _consume(client.stream_chat(ChatRequest(
            session_id=st.session_state["session"].session_id,
            insured_person_id=person, message=prompt, document_id=document_id)))
        _show_and_store(prompt, final)

    render_session_costs([r for _, r in st.session_state["history"]])
    _render_export(person)
    st.caption(t("disclaimer.general"))


if __name__ == "__main__":
    # Look functions up on the importable module so tests can patch get_client.
    import streamlit_ui.app as module

    module.main()
