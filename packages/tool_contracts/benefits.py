from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from domain import BenefitItem, UseCase
from tool_contracts.base import ToolSpec


class BenefitHistoryInput(BaseModel):
    """Period of the benefit history. Both bounds are optional and inclusive."""

    model_config = ConfigDict(extra="ignore")
    start_date: date | None = Field(None, description="Erster Tag des Zeitraums (YYYY-MM-DD)")
    end_date: date | None = Field(None, description="Letzter Tag des Zeitraums (YYYY-MM-DD)")

    @model_validator(mode="after")
    def _ordered(self) -> "BenefitHistoryInput":
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("start_date must not be after end_date")
        return self


class BenefitHistoryOutput(BaseModel):
    period_start: date | None
    period_end: date | None
    count: int
    items: list[BenefitItem]


BENEFIT_HISTORY_SPEC = ToolSpec(
    name="get_benefit_history",
    purpose="Liefert die Leistungen der angemeldeten versicherten Person in einem Zeitraum.",
    input_model=BenefitHistoryInput,
    output_model=BenefitHistoryOutput,
    use_cases=frozenset({UseCase.BENEFIT_HISTORY}),
    data_classification="sensitive",
    has_side_effect=False,
    timeout_s=10,
    error_codes=frozenset({"invalid_arguments", "timeout", "db_unavailable"}),
    idempotent=True,
    display="table",
)
