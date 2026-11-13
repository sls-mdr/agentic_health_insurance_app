from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from domain import ProfileSummary
from orchestrator_api.contracts import ChatResponse, FinalLine, GraphStep, SessionInfo, StepLine
from tool_contracts import ToolResult

pytestmark = pytest.mark.unit

APP = str(Path(__file__).resolve().parents[2] / "apps/streamlit_ui/app.py")


class FakeApiClient:
    def __init__(self, answer: str) -> None:
        self.answer = answer
        self.chat_requests = []

    def list_documents(self, session_id):
        from datetime import datetime

        from domain import DocumentSummary

        return [DocumentSummary(id="D-P001-1", kind="notice", title="Bescheid (N001)",
                                created_at=datetime(2026, 10, 12), source="seed")]

    def list_profiles(self):
        return [ProfileSummary(id="P001", display_name="Max Beispiel",
                               scenario="benefits_standard")]

    def create_session(self, person_id):
        return SessionInfo(session_id="s1", conversation_id="c1", insured_person_id=person_id)

    def stream_chat(self, req):
        self.chat_requests.append(req)
        yield StepLine(step=GraphStep(node="route_intent", label="Anliegen wird erkannt",
                                      status="completed", duration_ms=5))
        yield FinalLine(response=ChatResponse(
            conversation_id="c1", answer=self.answer, sources=[], steps=[], usage=None,
            pending_confirmation=None, rag_trace=None,
            tool_results=[ToolResult(tool_name="get_benefit_history", status="success",
                                     display="table",
                                     facts={"count": 1, "items": [{"date": "2025-03-01"}]})]))


def test_app_renders_answer(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    assert not at.exception
    at.chat_input[0].set_value("Welche Behandlungen hatte ich 2025?").run()
    assert not at.exception
    assert any("Antwort" in m.markdown[0].value for m in at.chat_message if m.markdown)


class PendingApiClient(FakeApiClient):
    def __init__(self) -> None:
        super().__init__(answer="Bitte bestätigen Sie diese Aktion: Test")
        self.confirm_calls = []

    def stream_chat(self, req):
        from orchestrator_api.contracts import Confirmation

        yield FinalLine(response=ChatResponse(
            conversation_id="c1", answer=self.answer, sources=[], steps=[], usage=None,
            tool_results=[], rag_trace=None,
            pending_confirmation=Confirmation(confirmation_id="cid", kind="action",
                                              summary="Test", data={"text": "hi"})))

    def stream_confirm(self, req):
        self.confirm_calls.append(req)
        yield FinalLine(response=ChatResponse(
            conversation_id="c1", answer="Erledigt.", sources=[], steps=[], usage=None,
            tool_results=[], rag_trace=None, pending_confirmation=None))


def test_confirmation_buttons_call_api_once(monkeypatch):
    client = PendingApiClient()
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Bitte ausführen").run()
    labels = [b.label for b in at.button]
    assert "Bestätigen" in labels and "Ablehnen" in labels
    next(b for b in at.button if b.label == "Bestätigen").click().run()
    assert not at.exception
    assert len(client.confirm_calls) == 1 and client.confirm_calls[0].decision == "approve"
    assert any("Erledigt." in m.markdown[0].value for m in at.chat_message if m.markdown)
    assert not [b for b in at.button if b.label == "Bestätigen" and not b.disabled]


def test_selected_notice_is_sent_with_chat(monkeypatch):
    client = FakeApiClient(answer="Antwort")
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    notice_box = next(sb for sb in at.sidebar.selectbox if sb.label == "Bescheid auswählen")
    notice_box.set_value("D-P001-1").run()
    at.chat_input[0].set_value("Erkläre meinen Bescheid").run()
    assert not at.exception and client.chat_requests[-1].document_id == "D-P001-1"


def test_help_example_is_sent_as_message(monkeypatch):
    client = FakeApiClient(answer="Antwort")
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    example = next(b for b in at.sidebar.button if b.label.startswith("Welche Leistungen"))
    example.click().run()
    assert not at.exception
    assert client.chat_requests[-1].message == example.label
