import pytest

from tests.contract.conftest import chat_req

pytestmark = pytest.mark.contract


def test_foreign_profile_is_403_and_audited(client, session_p001, publisher):
    r = client.post("/chat", json={"session_id": session_p001, "insured_person_id": "P002",
                                   "message": "x"})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "foreign_profile"
    assert "security.foreign_profile.denied" in [e.event_type for e in publisher.events]
    assert client.graph_env.model_calls() == 0


def test_rate_limit_429(client_low_limit):
    s = client_low_limit.post("/sessions", json={"insured_person_id": "P001"}).json()
    codes = [client_low_limit.post("/chat", json=chat_req(s["session_id"], "hi")).status_code
             for _ in range(3)]
    assert codes == [200, 200, 429]


def test_confirm_with_foreign_profile_is_403(client, session_p001):
    body = {"session_id": session_p001, "insured_person_id": "P002", "confirmation_id": "x",
            "decision": "approve"}
    assert client.post("/chat/confirm", json=body).status_code == 403
