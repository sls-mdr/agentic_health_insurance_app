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


def _new_session(client, person: str = "P001") -> str:
    return client.post("/sessions", json={"insured_person_id": person}).json()["session_id"]


def _chat(client, session_id: str, person: str = "P001") -> int:
    body = {"session_id": session_id, "insured_person_id": person, "message": "hi"}
    return client.post("/chat", json=body).status_code


def test_new_session_does_not_reset_the_limit(client_low_limit):
    """Feedback: the limit was per session, so a fresh session bypassed it."""
    codes = [_chat(client_low_limit, _new_session(client_low_limit)) for _ in range(3)]
    assert codes == [200, 200, 429]


def test_ip_limit_spans_profiles(client_low_ip_limit):
    """Switching profiles gets a fresh per-person bucket, but the IP bucket is shared."""
    c = client_low_ip_limit
    sessions = {p: _new_session(c, p) for p in ("P001", "P002")}  # 2 of 5 IP tokens
    codes = [_chat(c, sessions["P001"], "P001"), _chat(c, sessions["P002"], "P002"),
             _chat(c, sessions["P001"], "P001"), _chat(c, sessions["P002"], "P002")]
    assert codes == [200, 200, 200, 429]


def test_session_creation_is_ip_limited(client_low_ip_limit):
    codes = [client_low_ip_limit.post("/sessions", json={"insured_person_id": "P001"})
             .status_code for _ in range(6)]
    assert codes == [200] * 5 + [429]


def test_confirm_with_foreign_profile_is_403(client, session_p001):
    body = {"session_id": session_p001, "insured_person_id": "P002", "confirmation_id": "x",
            "decision": "approve"}
    assert client.post("/chat/confirm", json=body).status_code == 403
