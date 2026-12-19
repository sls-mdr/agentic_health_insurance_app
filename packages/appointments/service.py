"""Appointment service: the logic behind the seven agent tools.

The service only executes. Confirmation gates (fact, external transfer, booking,
cancellation) are applied by the callers before a method runs. Every method returns a
plain dict usable as a tool result. Event payloads carry only IDs and codes.
"""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date, datetime, time, timedelta
from typing import Any, get_args

from appointments.geo import haversine_km
from appointments.models import (
    AppointmentError,
    Lang,
    Mode,
    PersonInfo,
    Practice,
    Slot,
    StartKind,
    StartLocation,
    TravelLeg,
)
from appointments.ports import AppointmentStore, MemoryStore, PersonDirectory, TravelProvider
from appointments.slots import TZ, generate_slots, slots_between
from appointments.specialties import SPECIALTIES, match_specialty
from appointments.store_sql import NONE_SENTINEL
from appointments.texts import tt
from appointments.tools import (
    BookAppointmentArgs,
    CalculateTravelArgs,
    CancelAppointmentArgs,
    SaveProfileFactArgs,
    SearchAppointmentsArgs,
    SearchPracticesArgs,
)

EventSink = Callable[[str, dict], Awaitable[None]]

MAX_PRACTICES = 5
MAX_SLOTS_PER_PRACTICE = 3
HORIZON_DAYS = 14
DEPART_BEFORE_SLOT = timedelta(minutes=30)
DEFAULT_DEPART = time(9, 0)
_ALL_MODES: tuple[Mode, ...] = get_args(Mode)
_START_ORDER: tuple[StartKind, ...] = ("home", "work")
_DASH = "–"
_FACT_VALUES: dict[str, frozenset[str]] = {
    "has_car": frozenset({"true", "false"}),
    "needs_accessibility": frozenset({"true", "false"}),
    "preferred_mode": frozenset(_ALL_MODES),
    "preferred_start": frozenset(_START_ORDER),
    "preferred_time_of_day": frozenset({"morning", "afternoon", "evening"}),
    "preferred_language": frozenset({"de", "en"}),
}


def _parse_slot(slot_id: str) -> Slot:
    """Rebuild a generated slot from its ID; unknown or malformed IDs raise slot_unknown."""
    practice_id, _, stamp = slot_id.rpartition("-")
    try:
        start = datetime.strptime(stamp, "%Y%m%d%H%M").replace(tzinfo=TZ)
    except ValueError:
        raise AppointmentError("slot_unknown") from None
    for slot in generate_slots(practice_id, start.date()):
        if slot.id == slot_id:
            return slot
    raise AppointmentError("slot_unknown")


def _format_when(when: datetime, lang: Lang) -> str:
    local = when.astimezone(TZ)
    return f"{local:%d.%m.%Y, %H:%M} Uhr" if lang == "de" else f"{local:%a %d %b %Y, %H:%M}"


def _horizon(now: datetime) -> datetime:
    """End of the bookable window: midnight at today + HORIZON_DAYS (Europe/Berlin)."""
    today = now.astimezone(TZ).date()
    return datetime.combine(today + timedelta(days=HORIZON_DAYS), time(0), TZ)


def _is_valid_start(loc: StartLocation, info: PersonInfo) -> bool:
    """A start is unknown if the master address changed or is newer than the location."""
    ref = info.current_address_ref.get(loc.kind)
    if ref is not None and loc.address_ref is not None and ref != loc.address_ref:
        return False
    since = info.address_valid_from.get(loc.kind)
    return since is None or since <= loc.valid_from


def _normalise_fact(key: str, value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    if key in _FACT_VALUES:
        value = value.lower()
        if value not in _FACT_VALUES[key]:
            raise AppointmentError("invalid_fact")
    elif key == "max_travel_minutes":
        if not value.isdigit() or int(value) <= 0:
            raise AppointmentError("invalid_fact")
    elif not value:
        raise AppointmentError("invalid_fact")
    return value


class AppointmentService:
    def __init__(
        self,
        store: AppointmentStore,
        memory: MemoryStore,
        travel: TravelProvider,
        persons: PersonDirectory,
        *,
        on_event: EventSink | None = None,
        clock: Callable[[], datetime],
        travel_cache: dict[str, dict[str, Any]] | None = None,
    ):
        self._store = store
        self._memory = memory
        self._travel = travel
        self._persons = persons
        self._on_event = on_event
        self._clock = clock
        # person_id -> {"start": kind, "legs": {practice_id: [TravelLeg]}}; pass a shared
        # dict when the service is rebuilt per call so booking_summary still finds it.
        self._travel_cache = {} if travel_cache is None else travel_cache

    # --- helpers -----------------------------------------------------------------------

    async def _emit(self, event_type: str, payload: dict) -> None:
        if self._on_event is not None:
            await self._on_event(event_type, payload)

    async def _person(self, person_id: str) -> PersonInfo:
        info = await self._persons.get(person_id)
        if info is None:
            raise LookupError(f"unknown person: {person_id}")
        return info

    async def _facts(self, person_id: str) -> dict[str, str]:
        return {k: f.value for k, f in (await self._memory.current(person_id)).items()}

    async def _valid_starts(self, person_id: str) -> dict[StartKind, StartLocation]:
        info = await self._person(person_id)
        locs = {loc.kind: loc for loc in await self._store.start_locations(person_id)}
        return {k: locs[k] for k in _START_ORDER if k in locs and _is_valid_start(locs[k], info)}

    @staticmethod
    def _has_car(info: PersonInfo, facts: dict[str, str]) -> bool:
        fact = facts.get("has_car")
        return info.has_car if fact is None else fact == "true"

    # --- tools -------------------------------------------------------------------------

    async def profile_context(self, person_id: str) -> dict:
        info = await self._person(person_id)
        facts = await self._facts(person_id)
        starts = await self._valid_starts(person_id)
        known = [c.practice_id for c in await self._store.contacts(person_id)]
        await self._emit(
            "profile.context.loaded",
            {"person_id": person_id, "fact_keys": sorted(facts), "starts": list(starts)},
        )
        return {
            "starts": list(starts),
            "has_car": self._has_car(info, facts),
            "facts": facts,
            "known_practice_ids": known,
        }

    async def search_practices(self, person_id: str, args: SearchPracticesArgs) -> dict:
        specialty = match_specialty(args.specialty)
        if specialty is None:
            return {"error": "unknown_specialty", "specialties": list(SPECIALTIES)}
        await self._emit(
            "appointment.search.requested",
            {"person_id": person_id, "step": "practices", "specialty": specialty},
        )
        practices = await self._store.practices(specialty)
        if args.language is not None:
            practices = [p for p in practices if args.language in p.languages]
        if args.accessible_only:
            practices = [p for p in practices if p.accessible]
        known = {c.practice_id for c in await self._store.contacts(person_id)}
        starts = await self._valid_starts(person_id)
        preferred = (await self._facts(person_id)).get("preferred_start")
        # local distance only: the preferred start, else the first valid one (home first)
        origin = starts.get(preferred) or next(iter(starts.values()), None)  # type: ignore[arg-type]

        def distance(p: Practice) -> float | None:
            return None if origin is None else round(haversine_km(origin.location, p.location), 1)

        rows = [(p, p.id in known, distance(p)) for p in practices]
        rows.sort(key=lambda r: (not r[1], r[2] if r[2] is not None else 0.0, r[0].id))
        result = [
            {
                "id": p.id,
                "name": p.name,
                "district": p.district,
                "stop": p.stop,
                "languages": p.languages,
                "accessible": p.accessible,
                "known": is_known,
                "distance_km": dist,
            }
            for p, is_known, dist in rows[:MAX_PRACTICES]
        ]
        await self._emit(
            "appointment.search.completed",
            {
                "person_id": person_id,
                "step": "practices",
                "specialty": specialty,
                "practice_ids": [r["id"] for r in result],
            },
        )
        return {
            "specialty": specialty,
            "specialty_labels": SPECIALTIES[specialty],
            "distance_from": None if origin is None else origin.kind,
            "practices": result,
        }

    async def travel_options(self, person_id: str, args: CalculateTravelArgs) -> dict:
        starts = await self._valid_starts(person_id)
        if args.start is None:
            if len(starts) > 1:
                return {"needs": "start_location", "starts": list(starts)}
            if not starts:
                raise AppointmentError("location_unknown")
            start = next(iter(starts.values()))
        elif args.start in starts:
            start = starts[args.start]
        else:
            raise AppointmentError("location_unknown")

        info = await self._person(person_id)
        facts = await self._facts(person_id)
        modes = list(dict.fromkeys(args.modes or _ALL_MODES))
        if not self._has_car(info, facts):
            modes = [m for m in modes if m != "car"]
        preferred = facts.get("preferred_mode")
        if preferred in modes:
            modes.remove(preferred)
            modes.insert(0, preferred)  # type: ignore[arg-type]

        practices = []
        for pid in dict.fromkeys(args.practice_ids[:MAX_PRACTICES]):
            practice = await self._store.practice(pid)
            if practice is not None:
                practices.append(practice)

        depart = self._departure(args.slot_id)
        legs: list[TravelLeg] = await asyncio.gather(
            *(
                self._travel.leg(start.location, p.location, mode, depart)
                for p in practices
                for mode in modes
            )
        )
        by_practice = {
            p.id: legs[i * len(modes) : (i + 1) * len(modes)] for i, p in enumerate(practices)
        }
        unavailable = [leg.status == "unavailable" for leg in legs]
        if legs and all(unavailable):
            raise AppointmentError("travel_unavailable")
        self._travel_cache[person_id] = {"start": start.kind, "legs": by_practice}
        return {
            "start": start.kind,
            "options": [
                {"practice_id": pid, "legs": [leg.model_dump() for leg in practice_legs]}
                for pid, practice_legs in by_practice.items()
            ],
            "partial": any(unavailable),
        }

    def _departure(self, slot_id: str | None) -> datetime:
        if slot_id is not None:
            return _parse_slot(slot_id).start - DEPART_BEFORE_SLOT
        now = self._clock().astimezone(TZ)
        day = now.date()
        while day.weekday() >= 5 or datetime.combine(day, DEFAULT_DEPART, TZ) <= now:
            day += timedelta(days=1)
        return datetime.combine(day, DEFAULT_DEPART, TZ)

    async def search_appointments(self, person_id: str, args: SearchAppointmentsArgs) -> dict:
        now = self._clock().astimezone(TZ)
        today = now.date()
        horizon = _horizon(now)
        start, end, clipped = self._window(args.date_from, args.date_to, now, today, horizon)
        time_of_day = args.time_of_day or (await self._facts(person_id)).get(
            "preferred_time_of_day"
        )
        practice_ids = list(dict.fromkeys(args.practice_ids[:MAX_PRACTICES]))
        await self._emit(
            "appointment.search.requested",
            {"person_id": person_id, "step": "slots", "practice_ids": practice_ids},
        )
        booked = await self._store.booked_slot_ids(practice_ids, start, end)
        slots = []
        for pid in practice_ids:
            if await self._store.practice(pid) is None:
                continue
            free = [
                s
                for s in slots_between(pid, start, end)
                if s.start > now and s.id not in booked and self._matches(s, time_of_day)
            ]
            slots.extend(
                {"slot_id": s.id, "practice_id": pid, "start": s.start}
                for s in free[:MAX_SLOTS_PER_PRACTICE]
            )
        await self._emit(
            "appointment.search.completed",
            {
                "person_id": person_id,
                "step": "slots",
                "practice_ids": practice_ids,
                "slot_count": len(slots),
                "window_clipped": clipped,
            },
        )
        return {
            "slots": slots,
            "window_clipped": clipped,
            "time_of_day": time_of_day,
            "window": {"from": start, "to": end},
        }

    @staticmethod
    def _window(
        date_from: date | None,
        date_to: date | None,
        now: datetime,
        today: date,
        horizon: datetime,
    ) -> tuple[datetime, datetime, bool]:
        """Clip the requested days to [now, horizon); an empty result falls back to all."""
        last_day = horizon.date() - timedelta(days=1)
        clipped = (date_from is not None and (date_from < today or date_from > last_day)) or (
            date_to is not None and (date_to > last_day or date_to < today)
        )
        start = max(now, datetime.combine(date_from, time(0), TZ)) if date_from else now
        end = (
            min(horizon, datetime.combine(date_to + timedelta(days=1), time(0), TZ))
            if date_to
            else horizon
        )
        if start >= end:
            start, end = now, horizon
        return start, end, clipped

    @staticmethod
    def _matches(slot: Slot, time_of_day: str | None) -> bool:
        hour = slot.start.astimezone(TZ).hour
        if time_of_day == "morning":
            return hour < 12
        if time_of_day == "afternoon":
            return hour >= 12
        return True

    async def _resolve_slot(self, slot_id: str) -> tuple[Slot, Practice]:
        """A bookable slot belongs to a known practice and starts before the horizon."""
        slot = _parse_slot(slot_id)
        practice = await self._store.practice(slot.practice_id)
        if practice is None or slot.start >= _horizon(self._clock()):
            raise AppointmentError("slot_unknown")
        return slot, practice

    async def book(self, person_id: str, args: BookAppointmentArgs, idempotency_key: str) -> dict:
        slot, practice = await self._resolve_slot(args.slot_id)
        booking, created = await self._store.book(person_id, slot, idempotency_key, self._clock())
        if created:
            await self._emit(
                "appointment.booked",
                {
                    "person_id": person_id,
                    "booking_id": booking.id,
                    "practice_id": booking.practice_id,
                    "slot_id": booking.slot_id,
                },
            )
        return {
            "booking_id": booking.id,
            "practice": practice.name,
            "practice_id": booking.practice_id,
            "when": booking.start.astimezone(TZ),
            "status": "booked" if created else "already_booked",
        }

    async def cancel(self, person_id: str, args: CancelAppointmentArgs) -> dict:
        booking = await self._store.cancel(person_id, args.booking_id, self._clock())
        practice = await self._store.practice(booking.practice_id)
        await self._emit(
            "appointment.cancelled",
            {
                "person_id": person_id,
                "booking_id": booking.id,
                "practice_id": booking.practice_id,
            },
        )
        return {
            "booking_id": booking.id,
            "practice": practice.name if practice else booking.practice_id,
            "practice_id": booking.practice_id,
            "when": booking.start.astimezone(TZ),
            "status": "cancelled",
        }

    async def save_fact(
        self,
        person_id: str,
        args: SaveProfileFactArgs,
        *,
        conversation_id: str,
        confirmation_reference: str,
        idempotency_key: str,
    ) -> dict:
        value = _normalise_fact(args.key, args.value)
        fact = await self._memory.save(
            person_id,
            args.key,
            value,
            expected=NONE_SENTINEL if args.expected is None else args.expected,
            source="conversation",
            conversation_id=conversation_id,
            confirmation_reference=confirmation_reference,
            idempotency_key=idempotency_key,
            now=self._clock(),
        )
        action = "revoked" if value is None else "saved"
        await self._emit(
            "profile.fact.saved",
            {
                "person_id": person_id,
                "key": args.key,
                "action": action,
                "fact_id": fact.id if fact else None,
            },
        )
        return {"key": args.key, "value": fact.value if fact else None, "status": action}

    async def booking_summary(self, person_id: str, args: BookAppointmentArgs, lang: Lang) -> str:
        slot, practice = await self._resolve_slot(args.slot_id)
        cached = self._travel_cache.get(person_id)
        start_kind = args.start or (cached["start"] if cached else None)
        legs: list[TravelLeg] = []
        if cached and cached["start"] == start_kind:
            legs = cached["legs"].get(slot.practice_id, [])
        ok = {leg.mode: leg for leg in legs if leg.status == "ok"}
        mode = args.mode or next(iter(ok), None)
        leg = ok.get(mode) if mode else None
        return tt(
            "confirm.booking",
            lang,
            practice=practice.name,
            when=_format_when(slot.start, lang),
            start=tt(f"label.start.{start_kind}", lang) if start_kind else _DASH,
            mode=tt(f"label.mode.{mode}", lang) if mode else _DASH,
            duration=tt("label.minutes", lang, minutes=leg.duration_min) if leg else _DASH,
            shared=tt("label.shared_booking", lang),
        )

    async def cancellation_summary(
        self, person_id: str, args: CancelAppointmentArgs, lang: Lang
    ) -> str:
        """Fixed confirmation text; other people's or unknown bookings raise not_owner,
        an already cancelled one already_cancelled (as ``cancel`` would)."""
        own = await self._store.bookings(person_id, include_cancelled=True)
        booking = next((b for b in own if b.id == args.booking_id), None)
        if booking is None:
            raise AppointmentError("not_owner")
        if booking.status == "cancelled":
            raise AppointmentError("already_cancelled")
        practice = await self._store.practice(booking.practice_id)
        return tt(
            "confirm.cancellation",
            lang,
            practice=practice.name if practice else booking.practice_id,
            when=_format_when(booking.start, lang),
        )

    async def start_locations(self, person_id: str) -> dict[StartKind, StartLocation]:
        """The person's valid start locations (home before work); for confirmation texts."""
        return await self._valid_starts(person_id)
