import json

import httpx
import pytest

from app_settings import Settings
from tests.support.kafka import read_events


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings()


@pytest.fixture
def api(settings):
    with httpx.Client(base_url=settings.api_base_url, timeout=180) as client:
        yield client


def ndjson(response: httpx.Response) -> list[dict]:
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.iter_lines() if line]


def correlation_of(resp, settings, timeout_s: float = 15) -> str:
    """Correlation ID of the latest turn of this conversation (from its first event)."""
    import asyncio

    def found(evs):
        return any(e.event_type == "assistant.response.sent"
                   and e.conversation_id == resp.conversation_id for e in evs)

    events = asyncio.run(read_events(settings, ["customer-interactions"], timeout_s, found))
    received = [e for e in events if e.conversation_id == resp.conversation_id
                and e.event_type == "customer.message.received"]
    return received[-1].correlation_id


# --- shared API helpers ---------------------------------------------------------------

def new_session(api, person: str) -> dict:
    r = api.post("/sessions", json={"insured_person_id": person})
    r.raise_for_status()
    return r.json()


def chat(api, session: dict, message: str, **kw):
    from orchestrator_api.contracts import ChatResponse

    lines = ndjson(api.post("/chat", json={"session_id": session["session_id"],
                                           "insured_person_id": session["insured_person_id"],
                                           "message": message, **kw}))
    assert lines[-1]["type"] == "final", lines[-1]
    return ChatResponse.model_validate(lines[-1]["response"])


def confirm(api, session: dict, confirmation_id: str, decision: str, corrections=None):
    from orchestrator_api.contracts import ChatResponse

    lines = ndjson(api.post("/chat/confirm", json={
        "session_id": session["session_id"], "insured_person_id": session["insured_person_id"],
        "confirmation_id": confirmation_id, "decision": decision,
        "corrections": corrections or {}}))
    assert lines[-1]["type"] == "final", lines[-1]
    return ChatResponse.model_validate(lines[-1]["response"])


def answer_until_done(api, session: dict, response, replies: dict[str, str], max_turns: int = 3):
    """Answer the care flow's clarifying questions with fixed replies."""
    from domain.texts import t

    questions = {t(f"care.ask.{slot}"): slot for slot in replies}
    for _ in range(max_turns):
        slot = questions.get(response.answer)
        if slot is None:
            return response
        response = chat(api, session, replies[slot])
    return response


def event_types_for(session: dict, timeout_s: float = 10) -> list[str]:
    import asyncio

    from app_settings import Settings
    from event_contracts import Topic

    events = asyncio.run(read_events(Settings(), [t.value for t in Topic], timeout_s))
    return [e.event_type for e in events if e.conversation_id == session["conversation_id"]]


def first_notice(api, session: dict) -> str:
    docs = api.get(f"/sessions/{session['session_id']}/documents").json()
    return next(d["id"] for d in docs if d["kind"] == "notice")


def notice_titled(api, session: dict, needle: str) -> str:
    docs = api.get(f"/sessions/{session['session_id']}/documents").json()
    return next(d["id"] for d in docs if needle in d["title"])
