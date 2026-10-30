from pydantic import BaseModel, ConfigDict, Field

from domain import UseCase
from domain.notice import NoticeContent
from tool_contracts.base import ToolSpec


class ExtractNoticeInput(BaseModel):
    model_config = ConfigDict(extra="ignore")
    document_id: str = Field(description="id des ausgewählten Bescheids")


EXTRACT_NOTICE_SPEC = ToolSpec(
    name="extract_notice_content",
    purpose="Liest die wichtigsten Angaben aus einem Bescheid der Person aus.",
    input_model=ExtractNoticeInput, output_model=NoticeContent,
    use_cases=frozenset({UseCase.NOTICE_OBJECTION}), data_classification="sensitive",
    has_side_effect=False, timeout_s=60,
    error_codes=frozenset({"invalid_arguments", "not_found", "unreadable", "timeout",
                           "model_unavailable"}),
    idempotent=True, display="kv")
