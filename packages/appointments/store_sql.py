"""SQL implementations of the appointment ports (Postgres and SQLite).

Each public method opens its own session and commits on success. Datetimes are
written as UTC and normalised to UTC-aware on read (SQLite drops tzinfo).
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal, get_args

from sqlalchemy import and_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from appointments.models import (
    AppointmentError,
    Booking,
    FactKey,
    GeoPoint,
    PersonInfo,
    Practice,
    PracticeContact,
    ProfileFact,
    Slot,
    StartLocation,
)
from appointments.slots import slots_between
from appointments.tables import (
    appointment_booking,
    person,
    person_location,
    practice,
    practice_contact,
    profile_fact,
    profile_fact_consent,
)

SessionFactory = async_sessionmaker[AsyncSession]
NONE_SENTINEL = "__none__"
_FACT_KEYS = frozenset(get_args(FactKey))
ADDRESS_VALID_FROM = date(2015, 1, 1)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def _utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _utc_opt(dt: datetime | None) -> datetime | None:
    return None if dt is None else _utc(dt)


def _practice(r: Any) -> Practice:
    return Practice(
        id=r.id,
        name=r.name,
        specialty=r.specialty,
        street=r.street,
        postal_code=r.postal_code,
        district=r.district,
        stop=r.stop,
        location=GeoPoint(lat=r.lat, lon=r.lon),
        languages=list(r.languages),
        accessible=r.accessible,
    )


def _booking(r: Any) -> Booking:
    return Booking(
        id=r.id,
        person_id=r.person_id,
        slot_id=r.slot_id,
        practice_id=r.practice_id,
        start=_utc(r.start),
        status=r.status,
        idempotency_key=r.idempotency_key,
        created_at=_utc(r.created_at),
        cancelled_at=_utc_opt(r.cancelled_at),
    )


def _fact(r: Any) -> ProfileFact:
    return ProfileFact(
        id=r.id,
        person_id=r.person_id,
        key=r.key,
        value=r.value,
        source=r.source,
        conversation_id=r.conversation_id,
        valid_from=_utc(r.valid_from),
        valid_to=_utc_opt(r.valid_to),
    )


class SqlAppointmentStore:
    def __init__(self, session_factory: SessionFactory):
        self._sf = session_factory

    async def practices(self, specialty: str | None) -> list[Practice]:
        q = select(practice).order_by(practice.c.id)
        if specialty is not None:
            q = q.where(practice.c.specialty == specialty)
        async with self._sf() as s:
            return [_practice(r) for r in (await s.execute(q)).all()]

    async def practice(self, id: str) -> Practice | None:
        async with self._sf() as s:
            r = (await s.execute(select(practice).where(practice.c.id == id))).first()
        return _practice(r) if r else None

    async def booked_slot_ids(
        self, practice_ids: list[str], start: datetime, end: datetime
    ) -> set[str]:
        if not practice_ids:
            return set()
        q = select(appointment_booking.c.slot_id).where(
            appointment_booking.c.practice_id.in_(practice_ids),
            appointment_booking.c.status == "booked",
            appointment_booking.c.start >= _utc(start),
            appointment_booking.c.start < _utc(end),
        )
        async with self._sf() as s:
            return {r[0] for r in (await s.execute(q)).all()}

    async def book(
        self, person_id: str, slot: Slot, idempotency_key: str, now: datetime
    ) -> tuple[Booking, bool]:
        """Idempotent on ``idempotency_key``.

        A replayed key returns (existing, False) without re-validating the slot. If the
        key was used by a different person, slot_taken is raised (nothing is leaked).
        """
        async with self._sf() as s:
            existing = await self._by_key(s, idempotency_key)
            if existing is not None:
                if existing.person_id != person_id:
                    raise AppointmentError("slot_taken")
                return existing, False
            valid = slots_between(slot.practice_id, slot.start, slot.start + timedelta(minutes=1))
            if not any(v.id == slot.id and v.start == slot.start for v in valid):
                raise AppointmentError("slot_unknown")
            if slot.start <= now:
                raise AppointmentError("slot_past")
            row = {
                "id": _new_id("B"),
                "person_id": person_id,
                "slot_id": slot.id,
                "practice_id": slot.practice_id,
                "start": _utc(slot.start),
                "status": "booked",
                "idempotency_key": idempotency_key,
                "created_at": _utc(now),
                "cancelled_at": None,
            }
            try:
                await s.execute(appointment_booking.insert().values(**row))
                await s.commit()
            except IntegrityError:
                await s.rollback()
                existing = await self._by_key(s, idempotency_key)
                if existing is not None and existing.person_id == person_id:
                    return existing, False
                raise AppointmentError("slot_taken") from None
            return _booking(type("R", (), row)), True

    @staticmethod
    async def _by_key(s: AsyncSession, key: str) -> Booking | None:
        r = (
            await s.execute(
                select(appointment_booking).where(appointment_booking.c.idempotency_key == key)
            )
        ).first()
        return _booking(r) if r else None

    async def cancel(self, person_id: str, booking_id: str, now: datetime) -> Booking:
        """Unknown ids and other people's bookings both raise not_owner (no existence leak)."""
        async with self._sf() as s:
            r = (
                await s.execute(
                    select(appointment_booking).where(appointment_booking.c.id == booking_id)
                )
            ).first()
            if r is None or r.person_id != person_id:
                raise AppointmentError("not_owner")
            if r.status == "cancelled":
                raise AppointmentError("already_cancelled")
            await s.execute(
                update(appointment_booking)
                .where(appointment_booking.c.id == booking_id)
                .values(status="cancelled", cancelled_at=_utc(now))
            )
            await s.commit()
            r = (
                await s.execute(
                    select(appointment_booking).where(appointment_booking.c.id == booking_id)
                )
            ).one()
            return _booking(r)

    async def bookings(self, person_id: str, include_cancelled: bool = False) -> list[Booking]:
        q = select(appointment_booking).where(appointment_booking.c.person_id == person_id)
        if not include_cancelled:
            q = q.where(appointment_booking.c.status == "booked")
        q = q.order_by(appointment_booking.c.start, appointment_booking.c.id)
        async with self._sf() as s:
            return [_booking(r) for r in (await s.execute(q)).all()]

    async def contacts(self, person_id: str) -> list[PracticeContact]:
        q = (
            select(practice_contact)
            .where(practice_contact.c.person_id == person_id)
            .order_by(practice_contact.c.practice_id)
        )
        async with self._sf() as s:
            return [
                PracticeContact(
                    person_id=r.person_id, practice_id=r.practice_id, last_visit=r.last_visit
                )
                for r in (await s.execute(q)).all()
            ]

    async def start_locations(self, person_id: str) -> list[StartLocation]:
        q = (
            select(person_location)
            .where(person_location.c.person_id == person_id)
            .order_by(person_location.c.kind)
        )
        async with self._sf() as s:
            return [
                StartLocation(
                    person_id=r.person_id,
                    kind=r.kind,
                    label=r.label,
                    location=GeoPoint(lat=r.lat, lon=r.lon),
                    address_ref=r.address_ref,
                    valid_from=r.valid_from,
                )
                for r in (await s.execute(q)).all()
            ]


class SqlMemoryStore:
    def __init__(self, session_factory: SessionFactory):
        self._sf = session_factory

    async def current(self, person_id: str) -> dict[FactKey, ProfileFact]:
        q = select(profile_fact).where(
            profile_fact.c.person_id == person_id, profile_fact.c.valid_to.is_(None)
        )
        async with self._sf() as s:
            return {r.key: _fact(r) for r in (await s.execute(q)).all()}

    async def history(self, person_id: str, key: FactKey) -> list[ProfileFact]:
        q = (
            select(profile_fact)
            .where(profile_fact.c.person_id == person_id, profile_fact.c.key == key)
            .order_by(profile_fact.c.valid_from, profile_fact.c.id)
        )
        async with self._sf() as s:
            return [_fact(r) for r in (await s.execute(q)).all()]

    async def save(
        self,
        person_id: str,
        key: FactKey,
        value: str | None,
        *,
        expected: str | None,
        source: Literal["master_data", "conversation"],
        conversation_id: str | None,
        confirmation_reference: str,
        idempotency_key: str,
        now: datetime,
    ) -> ProfileFact | None:
        """Optimistic save. ``expected="__none__"`` requires that no current value exists.

        A replayed idempotency_key returns the stored fact (revocations store no row, so
        replaying a revoke yields stale_value). An equal value is a no-op returning current.
        """
        if key not in _FACT_KEYS:
            raise AppointmentError("invalid_fact")
        async with self._sf() as s:
            replay = (
                await s.execute(
                    select(profile_fact).where(profile_fact.c.idempotency_key == idempotency_key)
                )
            ).first()
            if replay is not None:
                if replay.person_id != person_id or replay.key != key:
                    raise AppointmentError("stale_value")
                return _fact(replay)
            revoked = (
                await s.execute(
                    select(profile_fact).where(
                        profile_fact.c.revoke_idempotency_key == idempotency_key
                    )
                )
            ).first()
            if revoked is not None:
                if revoked.person_id != person_id or revoked.key != key or value is not None:
                    raise AppointmentError("stale_value")
                return None
            cur = (
                await s.execute(
                    select(profile_fact).where(
                        and_(
                            profile_fact.c.person_id == person_id,
                            profile_fact.c.key == key,
                            profile_fact.c.valid_to.is_(None),
                        )
                    )
                )
            ).first()
            if cur is None:
                if expected != NONE_SENTINEL:
                    raise AppointmentError("stale_value")
            elif expected != cur.value:
                raise AppointmentError("stale_value")
            if value is None:
                if cur is None:
                    return None
                await self._end(s, cur.id, now, revoke_key=idempotency_key)
                await s.commit()
                return None
            if cur is not None and cur.value == value:
                return _fact(cur)
            if cur is not None:
                await self._end(s, cur.id, now)
            fid = _new_id("PF")
            try:
                await s.execute(
                    profile_fact.insert().values(
                        id=fid,
                        person_id=person_id,
                        key=key,
                        value=value,
                        source=source,
                        conversation_id=conversation_id,
                        valid_from=_utc(now),
                        valid_to=None,
                        idempotency_key=idempotency_key,
                    )
                )
                await s.execute(
                    profile_fact_consent.insert().values(
                        id=_new_id("PC"),
                        fact_id=fid,
                        confirmation_reference=confirmation_reference,
                        granted_at=_utc(now),
                    )
                )
                await s.commit()
            except IntegrityError:
                await s.rollback()
                raise AppointmentError("stale_value") from None
            r = (await s.execute(select(profile_fact).where(profile_fact.c.id == fid))).one()
            return _fact(r)

    @staticmethod
    async def _end(
        s: AsyncSession, fact_id: str, now: datetime, revoke_key: str | None = None
    ) -> None:
        await s.execute(
            update(profile_fact)
            .where(profile_fact.c.id == fact_id)
            .values(valid_to=_utc(now), revoke_idempotency_key=revoke_key)
        )


class SqlPersonDirectory:
    def __init__(self, session_factory: SessionFactory):
        self._sf = session_factory

    async def get(self, person_id: str) -> PersonInfo | None:
        async with self._sf() as s:
            r = (await s.execute(select(person).where(person.c.id == person_id))).first()
            if r is None:
                return None
            return (await self._build(s, [r]))[0]

    async def list_demo(self) -> list[PersonInfo]:
        async with self._sf() as s:
            rows = (await s.execute(select(person).order_by(person.c.id))).all()
            return await self._build(s, list(rows))

    @staticmethod
    async def _build(s: AsyncSession, rows: list[Any]) -> list[PersonInfo]:
        ids = [r.id for r in rows]
        locs = (
            await s.execute(select(person_location).where(person_location.c.person_id.in_(ids)))
        ).all()
        refs: dict[str, dict[str, str | None]] = {i: {"home": None, "work": None} for i in ids}
        valid: dict[str, dict[str, date]] = {i: {} for i in ids}
        for loc in locs:
            refs[loc.person_id][loc.kind] = loc.address_ref
            valid[loc.person_id][loc.kind] = loc.valid_from
        return [
            PersonInfo(
                id=r.id,
                display_name=r.display_name,
                has_car=r.has_car,
                insurance_number=r.insurance_number,
                current_address_ref=refs[r.id],
                address_valid_from=valid[r.id],
            )
            for r in rows
        ]
