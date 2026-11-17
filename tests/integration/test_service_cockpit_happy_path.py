"""Demo happy path without a model: an event reaches the cockpit via Kafka (`make demo-check`).

Uses its own consumer group and marks its events with source_service="demo-check", which the
running service-worker ignores (events stay in Kafka, so any later reader would see them).
Removes every row it created.
"""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import delete

from data_access import ServiceRepository
from data_access import models as m
from event_contracts import EventContext, KafkaEventPublisher
from service_worker.settings import ServiceSettings
from service_worker.worker import run

pytestmark = pytest.mark.integration


def _worker_settings(settings, group: str) -> ServiceSettings:
    return ServiceSettings(database_url=_db_url(), kafka_bootstrap=settings.kafka_bootstrap,
                           service_group_id=group, ignored_sources=frozenset())


def _db_url() -> str:
    import os

    return os.environ.get("DATABASE_URL", "postgresql+psycopg://kk:kk@localhost:5432/kk")


async def _publish(settings, events) -> None:
    publisher = KafkaEventPublisher(settings.kafka_bootstrap)
    await publisher.start()
    try:
        for e in events:
            await publisher.publish(e)
    finally:
        await publisher.stop()


async def _run_until(settings, group: str, done, timeout_s: float = 20) -> bool:
    stop = asyncio.Event()
    task = asyncio.create_task(run(_worker_settings(settings, group), stop))
    try:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_s
        while loop.time() < deadline:
            if await done():
                return True
            await asyncio.sleep(0.5)
        return False
    finally:
        stop.set()
        await task


class _TestContext(EventContext):
    def new_event(self, *args, **kwargs):
        return super().new_event(*args, source_service=SOURCE, **kwargs)


SOURCE = "demo-check"


def _ctx() -> EventContext:
    return _TestContext(correlation_id=f"TEST-{uuid4().hex[:8]}",
                        conversation_id=f"TEST-{uuid4().hex[:8]}", insured_person_id="P005",
                        use_case="care_guidance")


async def _cleanup(session, event_ids, callback_ids=()) -> None:
    # test workers replay earlier test events from Kafka too, so remove all test conversations
    await session.execute(delete(m.ServiceInbox).where(
        m.ServiceInbox.event_id.in_(event_ids) | m.ServiceInbox.conversation_id.like("TEST-%")))
    await session.execute(delete(m.ServiceEventLog).where(
        m.ServiceEventLog.event_id.in_(event_ids)
        | m.ServiceEventLog.conversation_id.like("TEST-%")))
    await session.execute(delete(m.CallbackRequest)
                          .where(m.CallbackRequest.id.in_(list(callback_ids))))
    await session.commit()


async def test_callback_reaches_cockpit(session, settings):
    cb_id = f"TEST-CB-{uuid4().hex[:8]}"
    session.add(m.CallbackRequest(id=cb_id, person_id="P005", contact_point_id="CP-sachsen-psp",
                                  topic="Pflegeberatung für die Mutter", phone="0151 2222222",
                                  preferred_time="afternoon", status="requested",
                                  idempotency_key=cb_id))
    await session.commit()
    event = _ctx().new_event("callback.requested",
                             {"callback_id": cb_id, "contact_point_id": "CP-sachsen-psp",
                              "preferred_time": "afternoon"},
                             actor_type="tool", data_classification="personal",
                             tool_name="request_callback")
    repo = ServiceRepository(session)

    async def arrived() -> bool:
        session.expire_all()
        return event.event_id in [r.event_id for r in await repo.inbox("callback")]

    try:
        await _publish(settings, [event])
        assert await _run_until(settings, f"service-cockpit-test-{uuid4().hex[:8]}", arrived)
        entry = next(r for r in await repo.inbox("callback") if r.event_id == event.event_id)
        assert entry.title.startswith("Rückruf angefragt") and entry.ref_id == cb_id
        assert "nachmittags" in entry.title
        details = await repo.callback_details(entry.ref_id)
        assert details is not None and details.name == "Erika Muster"
        assert details.phone == "0151 2222222"
    finally:
        await _cleanup(session, [event.event_id], [cb_id])


async def test_worker_catches_up_after_downtime(session, settings):
    group = f"service-cockpit-test-{uuid4().hex[:8]}"
    repo = ServiceRepository(session)
    first = _ctx().new_event("assistant.response.sent", {"chars": 10}, actor_type="agent",
                             data_classification="internal")

    async def logged(ids):
        session.expire_all()
        have = {r.event_id for r in await repo.recent_log(5000)}
        return set(ids) <= have

    missed = [_ctx().new_event("customer.message.received", {"chars": i}, actor_type="customer",
                               data_classification="personal") for i in range(3)]
    try:
        # worker runs once, commits its position, then stops
        await _publish(settings, [first])
        assert await _run_until(settings, group, lambda: logged([first.event_id]))
        # events arrive while the worker is down
        await _publish(settings, missed)
        assert not await logged([e.event_id for e in missed])
        # after the restart it catches up from its committed offset
        assert await _run_until(settings, group, lambda: logged([e.event_id for e in missed]))
    finally:
        await _cleanup(session, [first.event_id, *[e.event_id for e in missed]])
