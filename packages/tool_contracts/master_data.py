from typing import Literal

from pydantic import BaseModel, ConfigDict

from domain import UseCase
from domain.master_data import ChangeCheck, MasterDataField
from tool_contracts.base import ToolSpec


class GetInsuredProfileInput(BaseModel):
    model_config = ConfigDict(extra="ignore")


class MasterDataView(BaseModel):
    values: dict[MasterDataField, dict[str, str]]


class ValidateMasterDataInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    field: MasterDataField
    proposed: dict[str, str | None]


class UpdateMasterDataInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    field: MasterDataField
    proposed: dict[str, str]
    expected: dict[str, str]  # the old value the person saw when confirming


class MasterDataChanged(BaseModel):
    change_id: str
    field: MasterDataField
    status: Literal["changed", "already_changed"]
    before: dict[str, str]
    after: dict[str, str]


_USE_CASES = frozenset({UseCase.MASTER_DATA_CHANGE})

GET_INSURED_PROFILE_SPEC = ToolSpec(
    name="get_insured_profile", purpose="Liest die aktuellen Stammdaten der Person.",
    input_model=GetInsuredProfileInput, output_model=MasterDataView,
    use_cases=_USE_CASES, data_classification="personal", has_side_effect=False, timeout_s=10,
    error_codes=frozenset({"invalid_arguments", "unknown_person", "timeout"}),
    idempotent=True, display="table")

VALIDATE_MASTER_DATA_SPEC = ToolSpec(
    name="validate_master_data_change", purpose="Prüft eine gewünschte Stammdatenänderung.",
    input_model=ValidateMasterDataInput, output_model=ChangeCheck,
    use_cases=_USE_CASES, data_classification="personal", has_side_effect=False, timeout_s=10,
    error_codes=frozenset({"invalid_arguments", "unknown_person", "timeout"}),
    idempotent=True, display="table")

UPDATE_MASTER_DATA_SPEC = ToolSpec(
    name="update_master_data", purpose="Stammdaten ändern",
    input_model=UpdateMasterDataInput, output_model=MasterDataChanged,
    use_cases=_USE_CASES, data_classification="personal", has_side_effect=True, timeout_s=10,
    error_codes=frozenset({"invalid_arguments", "unknown_person", "stale_value",
                           "invalid_change", "confirmation_required", "audit_unavailable",
                           "write_failed", "timeout"}),
    idempotent=True, display="table")
