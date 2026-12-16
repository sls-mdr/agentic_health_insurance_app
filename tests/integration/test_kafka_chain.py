import asyncio

import pytest

from event_contracts import Topic
from tests.end_to_end.conftest import confirm
from tests.integration.conftest import care_flow_until_pending
from tests.support.kafka import read_events

pytestmark = pytest.mark.integration

RESUME_TURN = ["action.confirmation.granted", "tool.execution.requested", "callback.requested",
               "tool.execution.completed", "assistant.response.sent"]


def test_kafka_chain_is_readable(api, settings):
    session, cid = care_flow_until_pending(api)
    confirm(api, session, cid, "approve")

    def done(evs):
        # the outbox-worker delivers asynchronously: wait for the whole resume turn
        types = {e.event_id: e.event_type for e in evs
                 if e.conversation_id == session["conversation_id"]}
        return set(RESUME_TURN) <= set(types.values()) and any(
            e.event_type == "assistant.response.sent"
            and types.get(e.causation_id) == "tool.execution.completed" for e in evs)

    events = asyncio.run(read_events(settings, [t.value for t in Topic], 30, done))
    # delivery is at-least-once, so the same event may arrive twice
    mine = list({e.event_id: e for e in events
                 if e.conversation_id == session["conversation_id"]}.values())
    requested = next(e for e in mine if e.event_type == "action.confirmation.requested")
    chain = [e for e in mine if e.correlation_id == requested.correlation_id]
    by_id = {e.event_id: e for e in chain}

    # first part: customer.message.received → … → action.confirmation.requested
    back, cur = [], requested
    while cur is not None:
        back.append(cur.event_type)
        cur = by_id.get(cur.causation_id)
    assert back[-1] == "customer.message.received"

    # resume turn continues the same causation chain
    granted = next(e for e in chain if e.event_type == "action.confirmation.granted")
    assert granted.causation_id == requested.event_id
    forward, cur = [], granted
    children = {e.causation_id: e for e in chain}
    while cur is not None:
        forward.append(cur.event_type)
        cur = children.get(cur.event_id)
    assert forward == RESUME_TURN
    # every causation id points to an earlier event of the same chain
    assert all(e.causation_id is None or (e.causation_id in by_id and
               by_id[e.causation_id].occurred_at <= e.occurred_at) for e in chain)
