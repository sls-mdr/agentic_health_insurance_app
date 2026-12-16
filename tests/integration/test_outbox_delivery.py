"""The running outbox-worker delivers events and survives a Kafka outage (`make demo-check`).

No model needed. Pauses Kafka for a few seconds, so never run it during a presentation.
"""

import asyncio
import time
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select

from data_access import OutboxEventPublisher, make_engine, make_session_factory
from data_access.models import AuditOutbox
from event_contracts import Topic
from tests.integration.conftest import _db_url
from tests.support.kafka import DemoCheckContext, kafka_paused, read_events

pytestmark = pytest.mark.integration


@pytest.fixture
async def outbox():
    """(publisher, new events, count of unpublished ones) on the real database."""
    engine = make_engine(_db_url())
    factory = make_session_factory(engine)
    conversation = f"TEST-{uuid4().hex[:8]}"
    ctx = DemoCheckContext(correlation_id=conversation, conversation_id=conversation,
                           insured_person_id=None)
    mine = AuditOutbox.envelope["conversation_id"].as_string() == conversation

    def events(n: int):
        return [ctx.new_event("customer.message.received", {"chars": i}, actor_type="customer",
                              data_classification="personal") for i in range(n)]

    async def unpublished() -> int:
        async with factory() as s:
            return await s.scalar(select(func.count()).select_from(AuditOutbox).where(
                mine, AuditOutbox.published_at.is_(None)))

    yield OutboxEventPublisher(factory), events, unpublished
    async with factory() as s:
        await s.execute(delete(AuditOutbox).where(mine))
        await s.commit()
    await engine.dispose()


async def wait_until_published(unpublished, timeout_s: float) -> None:
    deadline = time.monotonic() + timeout_s
    while await unpublished():
        assert time.monotonic() < deadline, "events are still waiting in the outbox"
        await asyncio.sleep(0.5)


async def ids_in_kafka(settings, expected: list[str], timeout_s: float) -> list[str]:
    """Our event ids in topic order, duplicates removed (delivery is at-least-once)."""
    def done(events):
        return set(expected) <= {e.event_id for e in events}

    events = await read_events(settings, [Topic.CUSTOMER_INTERACTIONS.value], timeout_s, done)
    return list(dict.fromkeys(e.event_id for e in events if e.event_id in expected))


async def test_worker_delivers_outbox_event(outbox, settings):
    publisher, events, unpublished = outbox
    [event] = events(1)
    await publisher.publish(event)
    await wait_until_published(unpublished, 15)
    assert await ids_in_kafka(settings, [event.event_id], 15) == [event.event_id]


async def test_kafka_outage_loses_nothing_and_keeps_order(outbox, settings):
    publisher, events, unpublished = outbox
    sent = events(3)
    with kafka_paused():
        started = time.monotonic()
        for e in sent:
            await publisher.publish(e)
        assert time.monotonic() - started < 2  # the chat never waits for Kafka
        await asyncio.sleep(3)
        assert await unpublished() == 3
    await wait_until_published(unpublished, 60)
    ids = [e.event_id for e in sent]
    assert await ids_in_kafka(settings, ids, 60) == ids
