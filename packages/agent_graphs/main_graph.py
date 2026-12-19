from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph

from agent_graphs.confirmation import (
    after_execute,
    await_confirmation,
    execute_confirmed,
    prepare_confirmation,
)
from agent_graphs.guard import guard_node
from agent_graphs.nodes.begin_turn import begin_turn
from agent_graphs.nodes.finalize import fallback, finalize
from agent_graphs.nodes.route_intent import route_intent
from agent_graphs.nodes.safety import safety
from agent_graphs.nodes.validate_input import validate_input
from agent_graphs.runtime import GraphDeps, TurnContext
from agent_graphs.state import MainState
from agent_graphs.subgraphs.appointment_booking import build_appointment_subgraph
from agent_graphs.subgraphs.benefit_history import build_benefit_subgraph
from agent_graphs.subgraphs.care_guidance import build_care_subgraph
from agent_graphs.subgraphs.master_data_change import build_master_data_subgraph
from agent_graphs.subgraphs.notice_objection import (
    build_notice_subgraph,
    notice_after_review,
    notice_after_save,
)
from domain import Intent


def _after_check(state: MainState) -> str:
    # blocked by a check, or a guarded node already set a fixed answer
    return "finalize" if state.get("blocked") or state.get("answer") else "next"


def _after_route(state: MainState) -> str:
    if state.get("answer"):  # router failed and already set a fixed answer
        return "finalize"
    if state.get("intent") == Intent.BENEFIT_HISTORY.value:
        return "benefit_history"
    if state.get("intent") == Intent.CARE_GUIDANCE.value:
        return "care_guidance"
    if state.get("intent") == Intent.NOTICE_OBJECTION.value:
        return "notice_objection"
    if state.get("intent") == Intent.MASTER_DATA_CHANGE.value:
        return "master_data_change"
    if state.get("intent") == Intent.APPOINTMENT_BOOKING.value:
        return "appointment_booking"
    return "fallback"


def _after_use_case(state: MainState) -> str:
    return "prepare_confirmation" if state.get("pending") else "finalize"


def build_main_graph(deps: GraphDeps, checkpointer: BaseCheckpointSaver):
    """validate → safety → route → use-case subgraph → finalize.

    `deps` are passed per turn via TurnContext; kept here for symmetry and future wiring.
    """
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("begin_turn", begin_turn)
    g.add_node("validate_input", validate_input)
    g.add_node("safety", guard_node(safety))
    g.add_node("route_intent", guard_node(route_intent))
    g.add_node("benefit_history", build_benefit_subgraph())
    g.add_node("care_guidance", build_care_subgraph())
    g.add_node("notice_objection", build_notice_subgraph())
    g.add_node("master_data_change", build_master_data_subgraph())
    g.add_node("appointment_booking", build_appointment_subgraph())
    g.add_node("notice_after_review", guard_node(notice_after_review))
    g.add_node("notice_after_save", notice_after_save)
    g.add_node("fallback", fallback)
    g.add_node("prepare_confirmation", prepare_confirmation)
    g.add_node("await_confirmation", await_confirmation)
    g.add_node("execute_confirmed", guard_node(execute_confirmed))
    g.add_node("finalize", finalize)
    g.add_edge(START, "begin_turn")
    g.add_edge("begin_turn", "validate_input")
    g.add_conditional_edges("validate_input", _after_check,
                            {"finalize": "finalize", "next": "safety"})
    g.add_conditional_edges("safety", _after_check,
                            {"finalize": "finalize", "next": "route_intent"})
    g.add_conditional_edges("route_intent", _after_route,
                            {"benefit_history": "benefit_history", "care_guidance": "care_guidance",
                             "notice_objection": "notice_objection",
                             "master_data_change": "master_data_change",
                             "appointment_booking": "appointment_booking",
                             "fallback": "fallback", "finalize": "finalize"})
    for use_case_node in ("benefit_history", "care_guidance", "notice_objection",
                          "master_data_change", "appointment_booking",
                          "notice_after_review"):
        g.add_conditional_edges(use_case_node, _after_use_case,
                                {"prepare_confirmation": "prepare_confirmation",
                                 "finalize": "finalize"})
    g.add_edge("prepare_confirmation", "await_confirmation")
    g.add_edge("await_confirmation", "execute_confirmed")
    g.add_conditional_edges("execute_confirmed", after_execute,
                            {"finalize": "finalize",
                             "notice_after_review": "notice_after_review",
                             "notice_after_save": "notice_after_save",
                             "appointment_booking": "appointment_booking"})
    g.add_edge("notice_after_save", "finalize")
    g.add_edge("fallback", "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)
