"""Framework-free tool definitions shared by the main repo and the exam shell.

Each side builds its own binding (``ToolSpec`` / LangChain ``StructuredTool``) from
``TOOL_DEFS``. No tool takes a person ID: the person comes from the runtime context.
"""

from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from appointments.models import ConfirmationKind, FactKey, Lang, Mode, StartKind


class _Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GetProfileContextArgs(_Args):
    pass


class SearchPracticesArgs(_Args):
    specialty: str = Field(description="Specialty in the user's words, German or English.")
    language: Lang | None = Field(None, description="Only practices speaking this language.")
    accessible_only: bool = Field(False, description="Only barrier-free practices.")


class CalculateTravelArgs(_Args):
    start: StartKind | None = Field(
        None, description="Start location. Leave empty if the user has not said."
    )
    practice_ids: list[str] = Field(max_length=5, description="Up to 5 practice IDs.")
    modes: list[Mode] | None = Field(None, description="Modes to compute; default all allowed.")
    slot_id: str | None = Field(None, description="Chosen slot; departure is 30 min before it.")


class SearchAppointmentsArgs(_Args):
    practice_ids: list[str] = Field(min_length=1, max_length=5, description="1-5 practice IDs.")
    date_from: date | None = None
    date_to: date | None = None
    time_of_day: Literal["morning", "afternoon"] | None = None


class BookAppointmentArgs(_Args):
    slot_id: str
    start: StartKind | None = Field(None, description="Start location shown in the summary.")
    mode: Mode | None = Field(None, description="Travel mode shown in the summary.")


class CancelAppointmentArgs(_Args):
    booking_id: str


class SaveProfileFactArgs(_Args):
    key: FactKey
    value: str | None = Field(description="New value; null revokes the current fact.")
    expected: str | None = Field(
        None, description="The current value from get_profile_context; null if none is stored."
    )


@dataclass(frozen=True)
class ToolDef:
    name: str
    description: str
    args_model: type[BaseModel]
    confirmation: ConfirmationKind | None


TOOL_DEFS: tuple[ToolDef, ...] = (
    ToolDef(
        "get_profile_context",
        "Load the user's valid start locations (home/work), whether they have a car, "
        "stored profile facts and previously visited practices. Call this first.",
        GetProfileContextArgs,
        None,
    ),
    ToolDef(
        "search_practices",
        "Find up to 5 practices in Hamburg for a specialty, optionally filtered by "
        "language or accessibility. Known practices come first, then the nearest.",
        SearchPracticesArgs,
        None,
    ),
    ToolDef(
        "calculate_travel_options",
        "Compute real travel times from home or work to up to 5 practices per mode "
        "(transit, car, bike, foot) using external routing services. If the result is "
        "needs=start_location, ask the user where they start from.",
        CalculateTravelArgs,
        "external_transfer",
    ),
    ToolDef(
        "search_appointments",
        "List free slots (max 3 per practice) within the next 14 days, Mon-Fri 08-18, "
        "optionally morning or afternoon only.",
        SearchAppointmentsArgs,
        None,
    ),
    ToolDef(
        "book_appointment",
        "Book a free slot for the user. Requires the user's confirmation.",
        BookAppointmentArgs,
        "booking",
    ),
    ToolDef(
        "cancel_appointment",
        "Cancel one of the user's own bookings. Requires the user's confirmation.",
        CancelAppointmentArgs,
        "cancellation",
    ),
    ToolDef(
        "save_profile_fact",
        "Remember, change or forget (value=null) one profile fact for future "
        "conversations. Requires the user's confirmation for each fact.",
        SaveProfileFactArgs,
        "fact",
    ),
)

TOOL_BY_NAME: dict[str, ToolDef] = {d.name: d for d in TOOL_DEFS}
