"""Read model of the service cockpit, filled by the service worker from Kafka events.

The cockpit only looks up personal data in three cases, all triggered by an event:
callback details via the callback_id, before/after of a master-data change via the change_id,
and name/phone of the person after a crisis hint. The number of waiting outbox events is read
directly from Postgres: it cannot come from Kafka while Kafka is down.
"""

from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from data_access import models as m
from data_access.outbox import OutboxRepository
from domain.master_data import MasterDataField
from event_contracts import EventEnvelope

SECURITY_EVENTS = frozenset({"security.crisis.detected", "security.injection.detected",
                             "security.foreign_profile.denied"})


class CallbackDetails(BaseModel):
    name: str
    phone: str
    topic: str
    preferred_time: str | None
    contact_point: str
    created_at: datetime


class PersonContact(BaseModel):
    name: str
    phone: str | None


class MasterDataDetails(BaseModel):
    name: str
    field: MasterDataField
    before: dict[str, str]
    after: dict[str, str]
    changed_at: datetime


class CockpitStats(BaseModel):
    open_callbacks: int
    security: int
    objections: int
    log_entries: int
    last_occurred_at: datetime | None
    master_data: int = 0
    outbox_pending: int = 0


def inbox_kind(event: EventEnvelope) -> tuple[str, str | None] | None:
    """(kind, ref_id) when the event is work for the service team, else None."""
    if event.event_type == "callback.requested":
        return "callback", event.payload.get("callback_id")
    if event.event_type == "master_data.changed":
        return "master_data", event.payload.get("change_id")
    if event.event_type in SECURITY_EVENTS:
        return "security", None
    if event.event_type == "document.saved" and event.payload.get("kind") == "objection_draft":
        return "objection", event.payload.get("document_id")
    return None


class ServiceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def record(self, event: EventEnvelope, topic: str) -> bool:
        """Store the event in the log and, if it is work, in the inbox. Idempotent by event_id;
        returns True when the event was new. The caller commits."""
        new = await self._s.scalar(
            insert(m.ServiceEventLog).values(
                event_id=event.event_id, occurred_at=event.occurred_at,
                event_type=event.event_type, topic=topic, summary=event.summary,
                conversation_id=event.conversation_id, use_case=event.use_case,
                actor_type=event.actor_type, correlation_id=event.correlation_id,
                causation_id=event.causation_id,
            ).on_conflict_do_nothing(index_elements=["event_id"])
            .returning(m.ServiceEventLog.event_id))
        if new is None:
            return False
        work = inbox_kind(event)
        if work is not None:
            kind, ref_id = work
            await self._s.execute(insert(m.ServiceInbox).values(
                event_id=event.event_id, kind=kind, occurred_at=event.occurred_at,
                title=event.summary or event.event_type, event_type=event.event_type,
                conversation_id=event.conversation_id,
                insured_person_id=event.insured_person_id, ref_id=ref_id, status="open",
            ).on_conflict_do_nothing(index_elements=["event_id"]))
        return True

    async def inbox(self, kind: str, status: str = "open") -> list[m.ServiceInbox]:
        rows = await self._s.scalars(
            select(m.ServiceInbox).where(m.ServiceInbox.kind == kind,
                                         m.ServiceInbox.status == status)
            .order_by(m.ServiceInbox.occurred_at.desc()))
        return list(rows)

    async def mark_done(self, event_id: str) -> None:
        await self._s.execute(update(m.ServiceInbox).where(m.ServiceInbox.event_id == event_id)
                              .values(status="done", done_at=datetime.now(UTC)))

    async def recent_log(self, limit: int = 30) -> list[m.ServiceEventLog]:
        rows = await self._s.scalars(select(m.ServiceEventLog)
                                     .order_by(m.ServiceEventLog.occurred_at.desc()).limit(limit))
        return list(rows)

    async def trail(self, event_id: str) -> list[m.ServiceEventLog]:
        """All events with the same correlation_id as this event, oldest first."""
        own = await self._s.get(m.ServiceEventLog, event_id)
        if own is None or own.correlation_id is None:
            return []
        rows = await self._s.scalars(
            select(m.ServiceEventLog)
            .where(m.ServiceEventLog.correlation_id == own.correlation_id)
            .order_by(m.ServiceEventLog.occurred_at))
        return list(rows)

    async def master_data_details(self, change_id: str) -> MasterDataDetails | None:
        row = (await self._s.execute(
            select(m.MasterDataHistory, m.InsuredPerson)
            .join(m.InsuredPerson, m.InsuredPerson.id == m.MasterDataHistory.person_id)
            .where(m.MasterDataHistory.id == change_id))).first()
        if row is None:
            return None
        change, person = row
        return MasterDataDetails(name=f"{person.first_name} {person.last_name}",
                                 field=change.field, before=change.old_value,
                                 after=change.new_value, changed_at=change.changed_at)

    async def callback_details(self, callback_id: str) -> CallbackDetails | None:
        row = (await self._s.execute(
            select(m.CallbackRequest, m.InsuredPerson, m.ContactPoint)
            .join(m.InsuredPerson, m.InsuredPerson.id == m.CallbackRequest.person_id)
            .join(m.ContactPoint, m.ContactPoint.id == m.CallbackRequest.contact_point_id)
            .where(m.CallbackRequest.id == callback_id))).first()
        if row is None:
            return None
        cb, person, point = row
        return CallbackDetails(name=f"{person.first_name} {person.last_name}", phone=cb.phone,
                               topic=cb.topic, preferred_time=cb.preferred_time,
                               contact_point=point.name, created_at=cb.created_at)

    async def person_contact(self, person_id: str) -> PersonContact | None:
        person = await self._s.get(m.InsuredPerson, person_id)
        if person is None:
            return None
        return PersonContact(name=f"{person.first_name} {person.last_name}", phone=person.phone)

    async def stats(self) -> CockpitStats:
        async def count(kind: str) -> int:
            return await self._s.scalar(select(func.count()).select_from(m.ServiceInbox).where(
                m.ServiceInbox.kind == kind, m.ServiceInbox.status == "open")) or 0

        log_entries, last = (await self._s.execute(
            select(func.count(), func.max(m.ServiceEventLog.occurred_at)))).one()
        return CockpitStats(open_callbacks=await count("callback"),
                            security=await count("security"),
                            objections=await count("objection"),
                            master_data=await count("master_data"),
                            outbox_pending=await OutboxRepository(self._s).pending_count(),
                            log_entries=log_entries, last_occurred_at=last)
