import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from data_access.models import AuditOutbox, Base
from data_access.outbox import OutboxEventPublisher, OutboxRepository
from event_contracts import (
    EventContext,
    EventEnvelope,
    EventPublishError,
    InMemoryEventPublisher,
)
from outbox_worker.worker import publish_next

pytestmark = pytest.mark.unit


@pytest.fixture
async def factory():
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool,
                                 connect_args={"check_same_thread": False})
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


def event(n: int) -> EventEnvelope:
    ctx = EventContext(correlation_id="c", conversation_id="conv", insured_person_id="P001")
    return ctx.new_event("customer.message.received", {"chars": n}, actor_type="customer",
                         data_classification="personal")


async def rows(factory) -> list[AuditOutbox]:
    async with factory() as s:
        return list(await s.scalars(select(AuditOutbox).order_by(AuditOutbox.id)))


async def test_publish_stores_full_envelope(factory):
    e = event(1)
    await OutboxEventPublisher(factory).publish(e)
    [row] = await rows(factory)
    assert EventEnvelope.model_validate(row.envelope) == e and row.published_at is None


async def test_within_commits_and_rolls_back_with_callers_transaction(factory):
    publisher = OutboxEventPublisher(factory)
    with pytest.raises(RuntimeError):
        async with factory() as s, s.begin():
            await publisher.within(s).publish(event(1))
            raise RuntimeError
    assert await rows(factory) == []
    async with factory() as s, s.begin():
        await publisher.within(s).publish(event(2))
    assert [r.envelope["payload"] for r in await rows(factory)] == [{"chars": 2}]


async def test_unknown_event_type_never_enters_outbox(factory):
    bad = event(1).model_copy(update={"event_type": "foo.bar"})
    with pytest.raises(EventPublishError):
        await OutboxEventPublisher(factory).publish(bad)
    assert await rows(factory) == []


async def test_database_error_becomes_publish_error(factory):
    e = event(1)
    publisher = OutboxEventPublisher(factory)
    await publisher.publish(e)
    with pytest.raises(EventPublishError):
        await publisher.publish(e)  # same event_id violates the unique constraint
    assert len(await rows(factory)) == 1


async def test_outage_keeps_events_and_order(factory):
    sent, kafka = [event(1), event(2)], InMemoryEventPublisher()
    for e in sent:
        await OutboxEventPublisher(factory).publish(e)
    kafka.fail = True
    assert await publish_next(factory, kafka) == "failed"
    first = (await rows(factory))[0]
    assert (first.attempts, first.last_error, first.published_at) == (1, "EventPublishError", None)
    async with factory() as s:
        assert await OutboxRepository(s).pending_count() == 2
    kafka.fail = False
    assert [await publish_next(factory, kafka) for _ in range(3)] == \
        ["published", "published", "empty"]
    assert [e.event_id for e in kafka.events] == [e.event_id for e in sent]
    async with factory() as s:
        assert await OutboxRepository(s).pending_count() == 0
