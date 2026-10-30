import pytest

from tests.contract.conftest import chat_req, last_final

pytestmark = pytest.mark.contract


@pytest.fixture
def session_echo(client_with_echo) -> str:
    return client_with_echo.post("/sessions",
                                 json={"insured_person_id": "P001"}).json()["session_id"]


def test_confirm_twice_returns_409(client_with_echo, session_echo):
    final = last_final(client_with_echo.post("/chat", json=chat_req(session_echo,
                                                                    "Bitte ausführen")))
    pending = final["response"]["pending_confirmation"]
    assert pending["kind"] == "action"
    body = {"session_id": session_echo, "insured_person_id": "P001",
            "confirmation_id": pending["confirmation_id"], "decision": "approve"}
    first = client_with_echo.post("/chat/confirm", json=body)
    assert first.status_code == 200
    assert last_final(first)["response"]["pending_confirmation"] is None
    second = client_with_echo.post("/chat/confirm", json=body)
    assert second.status_code == 409 and second.json()["detail"]["code"] == "not_pending"
    assert client_with_echo.graph_env.echo_calls == 1


def test_confirm_unknown_session_404(client_with_echo):
    body = {"session_id": "nope", "insured_person_id": "P001", "confirmation_id": "x",
            "decision": "approve"}
    assert client_with_echo.post("/chat/confirm", json=body).status_code == 404
