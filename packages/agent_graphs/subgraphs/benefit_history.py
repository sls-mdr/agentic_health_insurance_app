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
    await turn.emit("model.private.response.created",
                    {"tool_results": len(outcome.tool_results), "aborted": outcome.aborted},
                    actor_type="agent", data_classification="internal",
                    model_route=role_for(UseCase.BENEFIT_HISTORY, "answer").value)
    if outcome.pending is not None:
        return {"active_use_case": UseCase.BENEFIT_HISTORY.value,
                "pending": outcome.pending.model_dump(),
                "tool_results": [r.model_dump(mode="json") for r in outcome.tool_results]}
    return {
        "active_use_case": UseCase.BENEFIT_HISTORY.value,
        "answer": outcome.answer or t("errors.model_unavailable"),
        "tool_results": [r.model_dump(mode="json") for r in outcome.tool_results],
    }


def build_benefit_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("answer_with_tools", guard_node(answer_with_tools))
    g.add_edge(START, "answer_with_tools")
    g.add_edge("answer_with_tools", END)
    return g.compile()
