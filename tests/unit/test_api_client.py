import json

import httpx
import pytest

from orchestrator_api.contracts import ChatRequest, FinalLine, StepLine
from streamlit_ui.api_client import ApiClient

pytestmark = pytest.mark.unit

FINAL = {"conversation_id": "c", "answer": "Antwort", "sources": [], "tool_results": [],
         "steps": [], "usage": None, "pending_confirmation": None, "rag_trace": None}


@pytest.fixture
def httpx_mock_ndjson():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/chat"
        body = "\n".join([
            json.dumps({"type": "step", "step": {"node": "route_intent", "label": "x",
                                                 "status": "completed", "duration_ms": 3}}),
            json.dumps({"type": "final", "response": FINAL}),
        ]) + "\n"
        return httpx.Response(200, content=body.encode(),
                              headers={"content-type": "application/x-ndjson"})

    return httpx.MockTransport(handler)


def test_stream_parsing(httpx_mock_ndjson):
    client = ApiClient("http://api", transport=httpx_mock_ndjson)
    lines = list(client.stream_chat(ChatRequest(session_id="s", insured_person_id="P001",
                                                message="x")))
    assert isinstance(lines[0], StepLine) and isinstance(lines[-1], FinalLine)
    assert lines[-1].response.answer == "Antwort"


def test_stream_confirm_409_becomes_error_line():
    from orchestrator_api.contracts import ConfirmRequest, ErrorLine

    transport = httpx.MockTransport(
        lambda req: httpx.Response(409, json={"detail": {"code": "not_pending"}}))
    lines = list(ApiClient("http://api", transport=transport).stream_confirm(
        ConfirmRequest(session_id="s", insured_person_id="P001", confirmation_id="c",
                       decision="approve")))
    assert len(lines) == 1 and isinstance(lines[0], ErrorLine)
    assert lines[0].code == "not_pending"


def test_stream_chat_429_becomes_error_line():
    from orchestrator_api.contracts import ErrorLine

    transport = httpx.MockTransport(lambda req: httpx.Response(
        429, json={"detail": {"code": "rate_limited", "message": "Bitte warten"}}))
    lines = list(ApiClient("http://api", transport=transport).stream_chat(
        ChatRequest(session_id="s", insured_person_id="P001", message="x")))
    assert isinstance(lines[0], ErrorLine) and lines[0].code == "rate_limited"
    assert lines[0].message == "Bitte warten"
