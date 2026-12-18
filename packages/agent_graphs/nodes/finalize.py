from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime

from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from domain.texts import t


async def fallback(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    # a use-case intent without its own node yet gets the neutral text, not "later"
    key = "fallback.later_phase" if state.get("intent") == "later_phase" else \
        "fallback.unclear"
    return {"answer": t(key)}


async def finalize(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    answer = state.get("answer") or t("errors.internal")
    if state.get("crisis_hint") and not state.get("blocked"):
        # the question is answered, but the help numbers come first (OWASP LLM: a rule
        # match is a signal, the classifier decides whether to block)
        answer = f"{t('crisis.notice')}\n\n{answer}"
    await runtime.context.emit(
        "assistant.response.sent",
        {"chars": len(answer), "blocked": bool(state.get("blocked")),
         "tool_results": len(state.get("tool_results") or [])},
        actor_type="agent", data_classification="internal")
    return {"answer": answer, "messages": [AIMessage(answer)]}
