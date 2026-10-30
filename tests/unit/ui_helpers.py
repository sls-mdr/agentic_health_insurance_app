"""Small builders for ChatResponse objects in UI/export tests."""

from model_gateway import ModelRole, UsageRecord
from orchestrator_api.contracts import ChatResponse, Usage
from rag.models import Source
from tool_contracts import ToolResult


def u(prompt: int, completion: int, cost: float | None) -> UsageRecord:
    return UsageRecord(role=ModelRole.PRIVATE_DATA, model="m", purpose="answer",
                       prompt_tokens=prompt, completion_tokens=completion, cost_usd=cost)


def resp(answer: str = "A", usage: list | None = None, sources: list | None = None,
         tool_results: list | None = None) -> ChatResponse:
    return ChatResponse(conversation_id="c", answer=answer, sources=sources or [],
                        tool_results=tool_results or [], steps=[],
                        usage=Usage.from_records(usage) if usage is not None else None,
                        pending_confirmation=None, rag_trace=None)


def src(n: int, title: str = "T", url: str = "https://x") -> Source:
    return Source(number=n, title=title, url=url, excerpt="e", score=.5, as_of="d",
                  collection="legal_knowledge", section="s")


def tr(name: str, facts: dict, status: str = "success") -> ToolResult:
    return ToolResult(tool_name=name, status=status, facts=facts)
