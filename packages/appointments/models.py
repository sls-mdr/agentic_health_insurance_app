from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

Lang = Literal["de", "en"]
Mode = Literal["transit", "car", "bike", "foot"]
StartKind = Literal["home", "work"]
ConfirmationKind = Literal["fact", "external_transfer", "booking", "cancellation"]
FactKey = Literal[
    "has_car",
    "preferred_mode",
    "preferred_start",
    "preferred_time_of_day",
    "max_travel_minutes",
    "preferred_language",
    "needs_accessibility",
    "preferred_contact_time",
]

ERROR_CODES = frozenset(
    {
        "slot_taken",
        "slot_past",
        "slot_unknown",
        "not_owner",
        "already_cancelled",
        "stale_value",
        "invalid_fact",
        "location_unknown",
        "travel_unavailable",
    }
)


class AppointmentError(Exception):
    def __init__(self, code: str):
        if code not in ERROR_CODES:
            raise ValueError(f"unknown appointment error code: {code}")
        super().__init__(code)
        self.code = code


class GeoPoint(BaseModel):
    model_config = ConfigDict(frozen=True)

    lat: float
    lon: float


class Practice(BaseModel):
    id: str
    name: str
    specialty: str
    street: str
    postal_code: str
    district: str
    stop: str
    location: GeoPoint
    languages: list[Lang]
    accessible: bool


class Slot(BaseModel):
    id: str
    practice_id: str
    start: datetime

    @classmethod
    def make(cls, practice_id: str, start: datetime) -> "Slot":
        return cls(id=f"{practice_id}-{start:%Y%m%d%H%M}", practice_id=practice_id, start=start)


class Booking(BaseModel):
    id: str
    person_id: str
    slot_id: str
    practice_id: str
    start: datetime
    status: Literal["booked", "cancelled"]
    idempotency_key: str
    created_at: datetime
    cancelled_at: datetime | None = None


class StartLocation(BaseModel):
    person_id: str
    kind: StartKind
    label: str
    location: GeoPoint
    address_ref: str | None = None
    valid_from: date


class PersonInfo(BaseModel):
    id: str
    display_name: str
    has_car: bool
    insurance_number: str
    current_address_ref: dict[StartKind, str | None]
    address_valid_from: dict[StartKind, date]


class ProfileFact(BaseModel):
    id: str
    person_id: str
    key: FactKey
    value: str
    source: Literal["master_data", "conversation"]
    conversation_id: str | None = None
    valid_from: datetime
    valid_to: datetime | None = None


class TravelLeg(BaseModel):
    mode: Mode
    status: Literal["ok", "unavailable"]
    duration_min: int | None = None
    distance_km: float | None = None
    transfers: int | None = None
    lines: list[str] = []


class PracticeContact(BaseModel):
    person_id: str
    practice_id: str
    last_visit: date
