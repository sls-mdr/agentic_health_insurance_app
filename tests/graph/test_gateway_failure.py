import pytest
from langchain_core.messages import AIMessage

from agent_graphs.nodes.route_intent import RouteDecision
from domain import Intent
from domain.texts import t
from model_gateway import GatewayError, ModelRole

pytestmark = pytest.mark.graph


async def test_graph_turn_with_gateway_error_returns_fixed_text(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.BENEFIT_HISTORY, confidence=0.9),
        AIMessage("", tool_calls=[{"name": "get_benefit_history", "args": {}, "id": "c1"}]),
        GatewayError("budget_exhausted")])
    out = await graph_env.run("Meine Leistungen bitte")
    assert out["answer"] == t("errors.model_unavailable") and out["tool_results"] == []
    assert graph_env.event_types()[-1] == "assistant.response.sent"


async def test_router_failure_returns_fixed_text(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [GatewayError("timeout")])
    out = await graph_env.run("Hallo")
    assert out["answer"] == t("errors.model_unavailable")


async def test_usage_event_per_model_call(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [RouteDecision(intent=Intent.UNCLEAR, confidence=0.4)])
    await graph_env.run("Hallo")
    # one usage event per model call (safety classifier + router)
    assert graph_env.event_types().count("model.usage.recorded") == graph_env.model_calls() == 2
    usage = [e for e in graph_env.events() if e.event_type == "model.usage.recorded"]
    assert {e.model_route for e in usage} == {"PRIVATE_DATA"}
    assert [e.payload["purpose"] for e in usage] == ["safety", "route"]
