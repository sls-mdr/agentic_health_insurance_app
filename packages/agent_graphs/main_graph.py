from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from agent_graphs.guard import guard_node
from agent_graphs.nodes.begin_turn import begin_turn
from agent_graphs.nodes.finalize import fallback, finalize
from agent_graphs.nodes.route_intent import route_intent
from agent_graphs.nodes.safety import safety
from agent_graphs.nodes.validate_input import validate_input
from agent_graphs.runtime import GraphDeps, TurnContext
from agent_graphs.state import MainState
from agent_graphs.subgraphs.benefit_history import build_benefit_subgraph
from domain import Intent


def _after_check(state: MainState) -> str:
    return "finalize" if state.get("blocked") else "next"


def _after_route(state: MainState) -> str:
    if state.get("answer"):  # router failed and already set a fixed answer
        return "finalize"
    if state.get("intent") == Intent.BENEFIT_HISTORY.value:
        return "benefit_history"
    return "fallback"


def build_main_graph(deps: GraphDeps, checkpointer: BaseCheckpointSaver):
    """validate → safety → route → use-case subgraph → finalize.

    `deps` are passed per turn via TurnContext; kept here for symmetry and future wiring.
    """
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("begin_turn", begin_turn)
    g.add_node("validate_input", validate_input)
    g.add_node("safety", safety)
    g.add_node("route_intent", guard_node(route_intent))
    g.add_node("benefit_history", build_benefit_subgraph())
    g.add_node("fallback", fallback)
    g.add_node("finalize", finalize)
    g.add_edge(START, "begin_turn")
    g.add_edge("begin_turn", "validate_input")
    g.add_conditional_edges("validate_input", _after_check,
                            {"finalize": "finalize", "next": "safety"})
    g.add_conditional_edges("safety", _after_check,
                            {"finalize": "finalize", "next": "route_intent"})
    g.add_conditional_edges("route_intent", _after_route,
                            {"benefit_history": "benefit_history", "fallback": "fallback",
                             "finalize": "finalize"})
    g.add_edge("benefit_history", "finalize")
    g.add_edge("fallback", "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)
