from uuid import uuid4

import pytest
from sqlalchemy import delete

from data_access import ServiceRepository
from data_access import models as m
from event_contracts import EventContext

pytestmark = pytest.mark.integration


def _event(event_type: str, payload: dict, person: str | None = "P005"):
    ctx = EventContext(correlation_id="TEST-c", conversation_id=f"TEST-{uuid4().hex[:8]}",
                       insured_person_id=person, use_case="care_guidance")
    return ctx.new_event(event_type, payload, actor_type="tool",
                         data_classification="personal")


async def _cleanup(session, event_ids, callback_ids=()):
    await session.execute(delete(m.ServiceInbox).where(m.ServiceInbox.event_id.in_(event_ids)))
    await session.execute(delete(m.ServiceEventLog)
                          .where(m.ServiceEventLog.event_id.in_(event_ids)))
    await session.execute(delete(m.CallbackRequest)
                          .where(m.CallbackRequest.id.in_(list(callback_ids))))
    await session.commit()


async def test_record_is_idempotent(session):
    repo = ServiceRepository(session)
    e = _event("security.injection.detected", {"source": "rule"})
    try:
        assert await repo.record(e, "security-events") is True
        assert await repo.record(e, "security-events") is False
        await session.commit()
        assert [r.event_id for r in await repo.inbox("security")].count(e.event_id) == 1
        assert [r.event_id for r in await repo.recent_log(500)].count(e.event_id) == 1
    finally:
        await _cleanup(session, [e.event_id])


async def test_callback_details_and_person_contact(session):
    cb_id = f"TEST-CB-{uuid4().hex[:8]}"
    session.add(m.CallbackRequest(id=cb_id, person_id="P005", contact_point_id="CP-sachsen-psp",
                                  topic="Pflegeberatung", phone="0151 2222222",
                                  preferred_time="nachmittags", status="requested",
                                  idempotency_key=cb_id))
    await session.commit()
    repo = ServiceRepository(session)
    try:
        details = await repo.callback_details(cb_id)
        assert details is not None and details.name == "Erika Muster"
        assert details.phone == "0151 2222222" and details.topic == "Pflegeberatung"
        assert "Pflegestützpunkt" in details.contact_point
        assert await repo.callback_details("TEST-CB-missing") is None
        contact = await repo.person_contact("P005")
        assert contact is not None and contact.name == "Erika Muster"
    finally:
        await _cleanup(session, [], [cb_id])


async def test_mark_done_moves_entry(session):
    repo = ServiceRepository(session)
    e = _event("callback.requested", {"callback_id": "TEST-CB-x"})
    try:
        await repo.record(e, "domain-events")
        await session.commit()
        assert e.event_id in [r.event_id for r in await repo.inbox("callback")]
        await repo.mark_done(e.event_id)
        await session.commit()
        assert e.event_id not in [r.event_id for r in await repo.inbox("callback")]
        assert e.event_id in [r.event_id for r in await repo.inbox("callback", "done")]
    finally:
        await _cleanup(session, [e.event_id])
