from datetime import datetime
from typing import Literal, Protocol

from appointments.models import (
    Booking,
    FactKey,
    GeoPoint,
    Mode,
    PersonInfo,
    Practice,
    PracticeContact,
    ProfileFact,
    Slot,
    StartLocation,
    TravelLeg,
)


class AppointmentStore(Protocol):
    async def practices(self, specialty: str | None) -> list[Practice]: ...

    async def practice(self, id: str) -> Practice | None: ...

    async def booked_slot_ids(
        self, practice_ids: list[str], start: datetime, end: datetime
    ) -> set[str]: ...

    async def book(
        self, person_id: str, slot: Slot, idempotency_key: str, now: datetime
    ) -> tuple[Booking, bool]:
        """Returns (booking, created); created is False for an idempotent replay."""
        ...

    async def cancel(self, person_id: str, booking_id: str, now: datetime) -> Booking: ...

    async def bookings(self, person_id: str, include_cancelled: bool = False) -> list[Booking]: ...

    async def contacts(self, person_id: str) -> list[PracticeContact]: ...

    async def start_locations(self, person_id: str) -> list[StartLocation]: ...


class MemoryStore(Protocol):
    async def current(self, person_id: str) -> dict[FactKey, ProfileFact]: ...

    async def history(self, person_id: str, key: FactKey) -> list[ProfileFact]: ...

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
        """value=None revokes the current fact."""
        ...


class TravelProvider(Protocol):
    async def leg(
        self, origin: GeoPoint, dest: GeoPoint, mode: Mode, depart_at: datetime
    ) -> TravelLeg: ...


class PersonDirectory(Protocol):
    async def get(self, person_id: str) -> PersonInfo | None: ...

    async def list_demo(self) -> list[PersonInfo]: ...
