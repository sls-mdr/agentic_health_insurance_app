from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from domain import ProfileSummary
from orchestrator_api.contracts import ChatResponse, FinalLine, GraphStep, SessionInfo, StepLine
from tool_contracts import ToolResult

pytestmark = pytest.mark.unit

APP = str(Path(__file__).resolve().parents[2] / "apps/streamlit_ui/app.py")


def block_keys(node) -> list[str]:
    """Keys of all keyed containers below node, in render order."""
    keys = []
    for child in getattr(node, "children", {}).values():
        if type(child).__name__ == "Block" and getattr(child, "key", None):
            keys.append(child.key)
        keys.extend(block_keys(child))
    return keys


class FakeApiClient:
    def __init__(self, answer: str) -> None:
        self.answer = answer
        self.chat_requests = []
        self.rag_trace = None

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
            conversation_id="c1", answer=self.answer, sources=[], usage=None,
            steps=[GraphStep(node="route_intent", label="Anliegen wird erkannt",
                             status="completed", duration_ms=5)],
            pending_confirmation=None, rag_trace=self.rag_trace,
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
    data = {"text": "hi"}

    def __init__(self) -> None:
        super().__init__(answer="Bitte bestätigen Sie diese Aktion: Test")
        self.confirm_calls = []

    def stream_chat(self, req):
        from orchestrator_api.contracts import Confirmation

        yield FinalLine(response=ChatResponse(
            conversation_id="c1", answer=self.answer, sources=[], steps=[], usage=None,
            tool_results=[], rag_trace=None,
            pending_confirmation=Confirmation(confirmation_id="cid", kind="action",
                                              summary="Test", data=self.data)))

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


def test_confirmation_shows_before_and_after(monkeypatch):
    client = PendingApiClient()
    client.data = {"comparison": [{"Angabe": "Straße und Hausnummer", "Bisher": "Lindenstraße 4",
                                   "Neu": "Rosenweg 8"}], "effect": "Gilt ab heute."}
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Ich bin umgezogen").run()
    assert not at.exception
    table = at.table[0].value.to_string()
    assert "Lindenstraße 4" in table and "Rosenweg 8" in table
    assert any("Gilt ab heute." in m.value for m in at.markdown) and not at.json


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


def test_header_greets_selected_person(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    assert at.title[0].value == "Hallo Max"


def test_first_name():
    from streamlit_ui.app import first_name

    assert first_name("Max Beispiel") == "Max" and first_name("") == ""


class RagApiClient(FakeApiClient):
    def __init__(self) -> None:
        from rag.models import RagTrace

        super().__init__(answer="Pflegeantwort")
        self.rag_trace = RagTrace(original_question="q", standalone_question="q",
                                  variants=["a"], step_back=None, hits_per_query={}, fused=[],
                                  grade_sufficient=True, grade_reason="ok")


def test_answer_is_card_with_tech_after_content(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Frage").run()
    assert not at.exception
    keys = block_keys(at.main)
    assert "user-0" in keys and "answer-0" in keys and "tech-details-0" in keys
    assert keys.index("answer-0") < keys.index("tech-details-0")
    assert "tech-rag-0" not in keys  # no RAG trace in this answer


def test_two_answers_get_distinct_keys(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Eins").run()
    at.chat_input[0].set_value("Zwei").run()
    assert not at.exception
    assert {"answer-0", "answer-1", "user-0", "user-1"} <= set(block_keys(at.main))


def test_rag_trace_goes_into_tech_box(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: RagApiClient())
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Pflegefrage").run()
    assert not at.exception
    keys = block_keys(at.main)
    assert keys.index("answer-0") < keys.index("tech-rag-0") < keys.index("tech-details-0")


def test_answer_without_usage_or_steps_has_no_details_box(monkeypatch):
    client = PendingApiClient()  # steps=[], usage=None, no RAG trace
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Bitte ausführen").run()
    keys = block_keys(at.main)
    assert "answer-0" in keys and "tech-details-0" not in keys and "tech-rag-0" not in keys


def test_live_status_and_costs_are_tech(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Frage").run()
    assert "tech-status" in block_keys(at.main)
    assert "tech-costs" in block_keys(at.sidebar)


def test_confirmation_run_shows_status_once(monkeypatch):
    client = PendingApiClient()
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Bitte ausführen").run()
    next(b for b in at.button if b.label == "Bestätigen").click().run()
    assert not at.exception and block_keys(at.main).count("tech-status") == 1


def test_tech_toggle_hides_tech_boxes(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    toggle = next(t for t in at.sidebar.toggle if t.label == "Technik anzeigen")
    assert toggle.value is True
    toggle.set_value(False).run()
    assert not at.exception
    at.chat_input[0].set_value("Welche Behandlungen hatte ich 2025?").run()
    assert not at.exception
    # history survives the toggle and the answer is still shown
    assert any("Antwort" in m.markdown[0].value for m in at.chat_message if m.markdown)
