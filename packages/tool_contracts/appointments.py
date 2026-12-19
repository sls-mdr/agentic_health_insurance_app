"""ToolSpecs for the appointment tools, built from the package's framework-free TOOL_DEFS."""

from pydantic import BaseModel, ConfigDict

from appointments.tools import TOOL_DEFS, ToolDef
from domain import UseCase
from tool_contracts.base import ToolSpec

# confirmations that write; external_transfer is gated via the policy's confirmation_tools
WRITE_CONFIRMATIONS = frozenset({"booking", "cancellation", "fact"})
TRAVEL_TOOL = "calculate_travel_options"

_COMMON_ERRORS = frozenset({"invalid_arguments", "timeout", "unknown_person"})
_ERRORS: dict[str, frozenset[str]] = {
    "calculate_travel_options": frozenset({"location_unknown", "travel_unavailable",
                                           "slot_unknown"}),
    "book_appointment": frozenset({"confirmation_required", "slot_unknown", "slot_past",
                                   "slot_taken"}),
    "cancel_appointment": frozenset({"confirmation_required", "not_owner",
                                     "already_cancelled"}),
    "save_profile_fact": frozenset({"confirmation_required", "invalid_fact", "stale_value"}),
}


class AppointmentToolOutput(BaseModel):
    """The service returns plain dicts; every key is kept as a fact."""

    model_config = ConfigDict(extra="allow")


def _spec(d: ToolDef) -> ToolSpec:
    use_cases = {UseCase.APPOINTMENT_BOOKING}
    if d.name == "save_profile_fact":
        use_cases.add(UseCase.CARE_GUIDANCE)
    writes = d.confirmation in WRITE_CONFIRMATIONS
    return ToolSpec(
        name=d.name, purpose=d.description, input_model=d.args_model,
        output_model=AppointmentToolOutput, use_cases=frozenset(use_cases),
        data_classification="personal", has_side_effect=writes,
        timeout_s=30 if d.name == TRAVEL_TOOL else 10,
        error_codes=_COMMON_ERRORS | _ERRORS.get(d.name, frozenset()),
        idempotent=True,
        display="kv")


APPOINTMENT_SPECS: dict[str, ToolSpec] = {d.name: _spec(d) for d in TOOL_DEFS}
