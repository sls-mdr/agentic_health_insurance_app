from typing import Literal

from pydantic import BaseModel

from model_gateway import UsageRecord
from rag.models import RagTrace, Source
from tool_contracts import ToolResult


class GraphStep(BaseModel):
    node: str
    label: str
    status: Literal["completed", "failed", "info"]
    duration_ms: int | None
    detail: dict = {}


class Usage(BaseModel):
    calls: list[UsageRecord]
    total_tokens: int
    total_cost_usd: float

    @classmethod
    def from_records(cls, records: list[UsageRecord]) -> "Usage":
        return cls(calls=records,
                   total_tokens=sum(r.prompt_tokens + r.completion_tokens for r in records),
                   total_cost_usd=sum(r.cost_usd or 0.0 for r in records))


class Confirmation(BaseModel):
    confirmation_id: str
    kind: Literal["action", "data_review"]
    summary: str
    data: dict


class ChatResponse(BaseModel):
    conversation_id: str
    answer: str
    sources: list[Source]
    tool_results: list[ToolResult]
    steps: list[GraphStep]
    usage: Usage | None
    pending_confirmation: Confirmation | None
    rag_trace: RagTrace | None
    blocked: bool = False


class ChatRequest(BaseModel):
    session_id: str
    insured_person_id: str
    message: str
    document_id: str | None = None


class ConfirmRequest(BaseModel):
    session_id: str
    insured_person_id: str
    confirmation_id: str
    decision: Literal["approve", "reject"]
    corrections: dict = {}


class SessionCreate(BaseModel):
    insured_person_id: str


class SessionInfo(BaseModel):
    session_id: str
    conversation_id: str
    insured_person_id: str


class StepLine(BaseModel):
    type: Literal["step"] = "step"
    step: GraphStep


class FinalLine(BaseModel):
    type: Literal["final"] = "final"
    response: ChatResponse


class ErrorLine(BaseModel):
    type: Literal["error"] = "error"
    code: str
    message: str
