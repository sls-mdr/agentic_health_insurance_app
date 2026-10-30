from pydantic import BaseModel, ConfigDict, Field

from domain import UseCase
from rag.models import Source
from tool_contracts.base import ToolSpec


class SearchKnowledgeInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    query: str = Field(min_length=2, max_length=300,
                       description="Suchanfrage zur Pflege, ohne Namen oder Nummern")


class SearchKnowledgeOutput(BaseModel):
    sources: list[Source]


SEARCH_HEALTH_INFO_SPEC = ToolSpec(
    name="search_verified_health_information",
    purpose="Sucht geprüfte Informationen zur Pflege in der Wissensbasis.",
    input_model=SearchKnowledgeInput, output_model=SearchKnowledgeOutput,
    use_cases=frozenset({UseCase.CARE_GUIDANCE}), data_classification="public",
    has_side_effect=False, timeout_s=15,
    error_codes=frozenset({"invalid_arguments", "timeout", "store_unavailable"}),
    idempotent=True, display="kv",
)
