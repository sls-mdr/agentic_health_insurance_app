from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from domain.texts import t


async def fallback(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    key = "fallback.later_phase" if state.get("intent") != "smalltalk_or_unclear" else \
        "fallback.unclear"
    return {"answer": t(key)}


async def finalize(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    answer = state.get("answer") or t("errors.internal")
    await runtime.context.emit(
        "assistant.response.sent",
        {"chars": len(answer), "blocked": bool(state.get("blocked")),
         "tool_results": len(state.get("tool_results") or [])},
        actor_type="agent", data_classification="internal")
    return {"answer": answer, "messages": [AIMessage(answer)]}
