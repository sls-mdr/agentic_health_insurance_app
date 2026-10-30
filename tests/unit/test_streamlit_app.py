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

    def list_profiles(self):
        return [ProfileSummary(id="P001", display_name="Max Beispiel",
                               scenario="benefits_standard")]

    def create_session(self, person_id):
        return SessionInfo(session_id="s1", conversation_id="c1", insured_person_id=person_id)

    def stream_chat(self, req):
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
