from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from domain import UseCase
from tool_contracts.base import ToolSpec


class FindContactPointInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    topic: Literal["pflegeberatung", "pflegestuetzpunkt"] = "pflegeberatung"


class ContactPointView(BaseModel):
    id: str
    name: str
    kind: str
    phone: str
    url: str


class ContactPointOutput(BaseModel):
    region: str
    points: list[ContactPointView]


class RequestCallbackInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    contact_point_id: str = Field(description="id aus dem Ergebnis von find_contact_point")
    topic: str = Field(max_length=200, description="kurzes Thema des Rückrufs")
    preferred_time: Literal["morning", "afternoon", "any"] = "any"


class CallbackOutput(BaseModel):
    callback_id: str
    status: Literal["requested", "already_requested"]
    contact_point_name: str
    phone_masked: str


FIND_CONTACT_POINT_SPEC = ToolSpec(
    name="find_contact_point",
    purpose="Findet fiktive Pflegestützpunkte und Pflegeberatungen in der Region der Person.",
    input_model=FindContactPointInput, output_model=ContactPointOutput,
    use_cases=frozenset({UseCase.CARE_GUIDANCE}), data_classification="internal",
    has_side_effect=False, timeout_s=10,
    error_codes=frozenset({"invalid_arguments", "timeout", "db_unavailable"}),
    idempotent=True, display="table")

REQUEST_CALLBACK_SPEC = ToolSpec(
    name="request_callback",
    purpose="Rückruf zur Pflegeberatung anfragen",
    input_model=RequestCallbackInput, output_model=CallbackOutput,
    use_cases=frozenset({UseCase.CARE_GUIDANCE}), data_classification="personal",
    has_side_effect=True, timeout_s=10,
    error_codes=frozenset({"invalid_arguments", "unknown_contact_point", "confirmation_required",
                           "audit_unavailable", "write_failed", "timeout"}),
    idempotent=True, display="kv")
