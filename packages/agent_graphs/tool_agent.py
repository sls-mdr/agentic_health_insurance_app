import json
from typing import Literal

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from pydantic import BaseModel

from agent_graphs.runtime import TurnContext
from domain import UseCase
from model_gateway.policy import role_for
from tool_contracts import ToolCallContext, ToolResult


class PendingAction(BaseModel):
    confirmation_id: str
    kind: Literal["action", "data_review"]
    tool_name: str | None
    args: dict
    summary: str
    data: dict
    requested_event_id: str | None = None


class ToolAgentOutcome(BaseModel):
    answer: str | None
    tool_results: list[ToolResult]
    pending: PendingAction | None = None
    aborted: bool = False


async def run_tool_agent(*, turn: TurnContext, use_case: UseCase, system_prompt: str,
                         messages: list[BaseMessage], insured_person_id: str,
                         conversation_id: str, max_rounds: int = 3) -> ToolAgentOutcome:
    """Model ↔ tool loop. Tools only run through the validating ToolRegistry."""
    deps = turn.deps
    names = [n for n in deps.tools.names() if use_case in deps.tools.spec(n).use_cases]
    tools = deps.tools.openai_tools(names)
    role = role_for(use_case, "answer")
    convo: list[BaseMessage] = [SystemMessage(system_prompt), *messages]
    results: list[ToolResult] = []
    ctx = ToolCallContext(insured_person_id=insured_person_id, conversation_id=conversation_id,
                          events=turn.events, publisher=deps.publisher,
                          session_factory=deps.session_factory, today=turn.today)
    for _ in range(max_rounds):
        reply: AIMessage = await turn.gateway.with_tools(role, convo, tools, purpose="answer",
                                                         usage=turn.usage)
        if not reply.tool_calls:
            return ToolAgentOutcome(answer=str(reply.content), tool_results=results)
        convo.append(reply)
        for call in reply.tool_calls:
            if call["name"] not in names:
                await turn.emit("security.tool.denied", {"use_case": use_case.value},
                                actor_type="system", data_classification="internal",
                                tool_name=call["name"])
                content = json.dumps({"status": "rejected", "error_code": "tool_not_allowed"})
            else:
                result = await deps.tools.execute(call["name"], call.get("args") or {}, ctx)
                results.append(result)
                content = result.model_dump_json()
            convo.append(ToolMessage(content=content, tool_call_id=call["id"]))
    return ToolAgentOutcome(answer=None, tool_results=results, aborted=True)
