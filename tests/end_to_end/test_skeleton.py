import pytest

from orchestrator_api.contracts import ChatResponse
from tests.end_to_end.conftest import correlation_of, ndjson
from tests.support.kafka import consume_events

pytestmark = pytest.mark.e2e


def test_benefit_question_end_to_end(api, settings):
    s = api.post("/sessions", json={"insured_person_id": "P001"}).json()
    lines = ndjson(api.post("/chat", json={"session_id": s["session_id"],
                                           "insured_person_id": "P001",
                                           "message": "Welche Behandlungen hatte ich 2025?"}))
    resp = ChatResponse.model_validate(lines[-1]["response"])
    items = resp.tool_results[0].facts["items"]
    assert resp.tool_results[0].status == "success" and items
    assert all(i["date"].startswith("2025") for i in items)
    events = consume_events(correlation_of(resp, settings), settings, timeout_s=15)
    types = [e.event_type for e in events]
    assert types[0] == "customer.message.received" and types[-1] == "assistant.response.sent"
    assert {e.correlation_id for e in events} == {events[0].correlation_id}
    assert all(b.causation_id == a.event_id for a, b in zip(events, events[1:]))
