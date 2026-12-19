import json
from collections.abc import Callable
from typing import Literal
from uuid import uuid4

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from pydantic import BaseModel

from agent_graphs.prompts import delimit_user_messages
from agent_graphs.runtime import TurnContext
from domain import UseCase
from domain.texts import t
from model_gateway.policy import POLICIES, role_for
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


def tool_context(turn: TurnContext, state: dict, idempotency_key: str | None = None
                 ) -> ToolCallContext:
    deps = turn.deps
    return ToolCallContext(insured_person_id=state["insured_person_id"],
                           conversation_id=state["conversation_id"], events=turn.events,
                           publisher=deps.publisher, session_factory=deps.session_factory,
                           today=turn.today, idempotency_key=idempotency_key,
                           extras={"store": deps.store, "gateway": turn.gateway,
                                   "usage": turn.usage, "travel": deps.travel,
                                   "travel_cache": deps.travel_cache})


def needs_confirmation(turn: TurnContext, use_case: UseCase, tool_name: str) -> bool:
    spec = turn.deps.tools.spec(tool_name)
    return spec.has_side_effect or tool_name in POLICIES[use_case].confirmation_tools


def pending_for(turn: TurnContext, tool_name: str, args: dict) -> PendingAction:
    spec = turn.deps.tools.spec(tool_name)
    details = ", ".join(f"{k}: {v}" for k, v in args.items())
    summary = f"{spec.purpose} ({details})" if details else spec.purpose
    return PendingAction(confirmation_id=uuid4().hex, kind="action", tool_name=tool_name,
                         args=args, summary=summary, data=args)


CORRECTION_INSTRUCTION = (
    "The previous tool call was invalid. Check the tool name and the argument schema, "
    "then call the tool once more with corrected arguments, or answer without tools."
)


def _correction(result: dict) -> str:
    return json.dumps({**result, "instruction": CORRECTION_INSTRUCTION})


def _skipped(turn: TurnContext, skip: Callable[[str, dict], bool] | None, name: str,
             args: dict) -> bool:
    if skip is None or turn.deps.tools.spec(name).has_side_effect:
        return False
    return skip(name, args)


async def run_tool_agent(*, turn: TurnContext, use_case: UseCase, system_prompt: str,
                         messages: list[BaseMessage], insured_person_id: str,
                         conversation_id: str, max_rounds: int = 3,
                         skip_confirmation: Callable[[str, dict], bool] | None = None,
                         context: list[BaseMessage] | None = None) -> ToolAgentOutcome:
    """Model <-> tool loop (Spec 4.9).

    - Only tools allowed by the use-case policy are offered and executed.
    - An invalid call (bad arguments, unknown or disallowed tool) gets one correction
      round; a second invalid call in the same turn aborts.
    - Side-effect tools are never executed here; they become a PendingAction.
    - Timeouts are reported to the model and never retried automatically.
    - `skip_confirmation(name, args)` may lift a policy confirmation for one call (e.g. an
      external transfer the person already agreed to); it never lifts one for a tool
      with a side effect. `context` messages follow the conversation (e.g. results of a
      confirmed action).
    """
    deps = turn.deps
    registered = set(deps.tools.names())
    names = sorted(POLICIES[use_case].allowed_tools & registered)
    tools = deps.tools.openai_tools(names)
    role = role_for(use_case, "answer")
    convo: list[BaseMessage] = [SystemMessage(system_prompt), *delimit_user_messages(messages),
                                *(context or [])]
    results: list[ToolResult] = []
    invalid_calls = 0
    ctx = tool_context(turn, {"insured_person_id": insured_person_id,
                              "conversation_id": conversation_id})
    aborted = ToolAgentOutcome(answer=t("errors.tool_failed"), tool_results=results,
                               aborted=True)

    for _ in range(max_rounds):
        reply: AIMessage = await turn.gateway.with_tools(role, convo, tools, purpose="answer",
                                                         usage=turn.usage)
        if not reply.tool_calls:
            return ToolAgentOutcome(answer=str(reply.content), tool_results=results)
        convo.append(reply)
        for call in reply.tool_calls:
            name, args = call["name"], call.get("args") or {}
            if name not in names:
                await turn.emit("security.tool.denied", {"use_case": use_case.value},
                                actor_type="system", data_classification="internal",
                                tool_name=name)
                invalid_calls += 1
                if invalid_calls > 1:
                    return aborted
                content = _correction({"status": "rejected", "error_code": "tool_not_allowed"})
            elif needs_confirmation(turn, use_case, name) and not _skipped(
                    turn, skip_confirmation, name, args):
                return ToolAgentOutcome(answer=None, tool_results=results,
                                        pending=pending_for(turn, name, args))
            else:
                result = await deps.tools.execute(name, args, ctx)
                results.append(result)
                content = result.model_dump_json()
                if result.error_code == "invalid_arguments":
                    invalid_calls += 1
                    if invalid_calls > 1:
                        return aborted
                    content = _correction(result.model_dump(mode="json"))
            convo.append(ToolMessage(content=content, tool_call_id=call["id"]))
    return aborted
