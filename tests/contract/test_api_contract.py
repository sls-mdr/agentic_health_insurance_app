import pytest

from orchestrator_api.contracts import ChatResponse
from tests.contract.conftest import ndjson

pytestmark = pytest.mark.contract


def test_chat_streams_steps_then_final(client, session_p001):
    lines = ndjson(client.post("/chat", json={"session_id": session_p001,
                                              "insured_person_id": "P001",
                                              "message": "Welche Behandlungen hatte ich 2025?"}))
    assert lines[-1]["type"] == "final" and all(x["type"] == "step" for x in lines[:-1])
    resp = ChatResponse.model_validate(lines[-1]["response"])
    assert resp.tool_results[0].tool_name == "get_benefit_history"
    assert resp.usage.total_tokens > 0
    assert any(x["step"]["node"] == "route_intent" for x in lines[:-1])
    assert all(x["step"]["label"] for x in lines[:-1])


def test_unknown_session_is_404(client):
    r = client.post("/chat", json={"session_id": "nope", "insured_person_id": "P001",
                                   "message": "x"})
    assert r.status_code == 404


def test_profiles_list(client):
    assert {"P001", "P002"} <= {p["id"] for p in client.get("/profiles").json()}


def test_session_for_unknown_profile_is_404(client):
    assert client.post("/sessions", json={"insured_person_id": "P999"}).status_code == 404


def test_health_live(client):
    assert client.get("/health/live").json() == {"status": "ok"}


def test_debug_cloud_prompts_hidden_by_default(client):
    assert client.get("/debug/cloud-prompts").status_code == 404
