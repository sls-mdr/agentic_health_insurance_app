import pytest

from orchestrator_api.contracts import ChatResponse
from tests.contract.conftest import chat_req, ndjson

pytestmark = pytest.mark.contract


def test_response_contains_rag_trace_and_info_steps(client_rag, session_p005):
    lines = ndjson(client_rag.post("/chat", json=chat_req(session_p005, "Was ist Pflegeberatung?",
                                                          person="P005")))
    resp = ChatResponse.model_validate(lines[-1]["response"])
    assert resp.sources and resp.rag_trace
    info = [x["step"] for x in lines if x["type"] == "step" and x["step"]["status"] == "info"]
    assert info and {s["node"] for s in info} >= {"translate_query", "retrieve"}
    assert next(s for s in info if s["node"] == "translate_query")["label"] == \
        "Suchvarianten werden erzeugt"
