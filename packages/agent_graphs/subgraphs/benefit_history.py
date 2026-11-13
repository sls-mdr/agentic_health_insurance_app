from datetime import date

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from agent_graphs.guard import guard_node
from agent_graphs.prompts import benefit_prompt
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from agent_graphs.tool_agent import run_tool_agent
from domain import UseCase
from domain.texts import t
from model_gateway.policy import role_for

HISTORY_WINDOW = 6


async def answer_with_tools(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    outcome = await run_tool_agent(
        turn=turn, use_case=UseCase.BENEFIT_HISTORY, system_prompt=benefit_prompt(turn.today),
        messages=state.get("messages", [])[-HISTORY_WINDOW:],
        insured_person_id=state["insured_person_id"],
        conversation_id=state["conversation_id"])
    base = {"active_use_case": UseCase.BENEFIT_HISTORY.value}
    if outcome.pending is not None:
        return {**base, "pending": outcome.pending.model_dump(), "tool_results": []}
    successes = [r for r in outcome.tool_results if r.status == "success"]
    if outcome.aborted or (outcome.tool_results and not successes):
        # Story 1: never show an incomplete overview
        return {**base, "answer": t("errors.tool_failed"), "tool_results": [],
                "awaiting_input": False}
    if not outcome.tool_results:
        # no tool call: the model asked for the period (one clarifying question)
        return {**base, "answer": outcome.answer or t("errors.tool_failed"),
                "tool_results": [], "awaiting_input": True}
    await turn.emit("model.private.response.created",
                    {"tool_results": len(successes)}, actor_type="agent",
                    data_classification="internal",
                    model_route=role_for(UseCase.BENEFIT_HISTORY, "answer").value)
    return {**base, "answer": outcome.answer or t("errors.tool_failed"),
            "tool_results": [successes[-1].model_dump(mode="json")], "awaiting_input": False}


def _de(iso: str | None) -> str:
    return date.fromisoformat(iso).strftime("%d.%m.%Y") if iso else "–"


async def benefit_empty_check(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    """Deterministic: an empty period gets a fixed text, whatever the model wrote."""
    results = state.get("tool_results") or []
    if results and results[-1]["tool_name"] == "get_benefit_history" and \
            results[-1]["facts"].get("count") == 0:
        facts = results[-1]["facts"]
        return {"answer": t("benefits.none_in_period", start=_de(facts.get("period_start")),
                            end=_de(facts.get("period_end")))}
    return {}


def build_benefit_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("answer_with_tools", guard_node(answer_with_tools))
    g.add_node("benefit_empty_check", benefit_empty_check)
    g.add_edge(START, "answer_with_tools")
    g.add_edge("answer_with_tools", "benefit_empty_check")
    g.add_edge("benefit_empty_check", END)
    return g.compile()
