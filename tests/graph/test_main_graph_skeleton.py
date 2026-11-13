import json

import pytest
from langchain_core.messages import AIMessage

from agent_graphs.nodes.route_intent import RouteDecision
from domain import Intent
from domain.texts import t
from model_gateway import ModelRole

pytestmark = pytest.mark.graph


async def test_benefit_question_runs_tool_and_answers(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.BENEFIT_HISTORY, confidence=0.9),
        AIMessage("", tool_calls=[{"name": "get_benefit_history",
                                   "args": {"start_date": "2025-01-01", "end_date": "2025-12-31"},
                                   "id": "c1"}]),
        AIMessage("2025 hatten Sie 3 Behandlungen."),
    ])
    out = await graph_env.run("Welche Behandlungen hatte ich 2025?")
    assert out["answer"] == "2025 hatten Sie 3 Behandlungen."
    assert out["tool_results"][0]["tool_name"] == "get_benefit_history"
    assert out["tool_results"][0]["facts"]["count"] >= 3
    types = [e for e in graph_env.event_types() if e != "model.usage.recorded"]
    assert types == [
        "customer.message.received", "intent.benefit_history.detected",
        "tool.execution.requested", "tool.execution.completed",
        "model.private.response.created", "assistant.response.sent"]
    assert graph_env.causation_is_linear()


async def test_empty_message_reaches_no_model(graph_env):
    out = await graph_env.run("   ")
    assert out["blocked"] and out["answer"] == t("validation.empty")
    assert graph_env.model_calls() == 0


async def test_later_phase_intent_gets_fixed_text(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA,
                     [RouteDecision(intent=Intent.LATER_PHASE, confidence=0.9)])
    out = await graph_env.run("Ich will einen Arzttermin")
    assert out["answer"] == t("fallback.later_phase")


async def test_raw_message_text_not_in_events(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [RouteDecision(intent=Intent.UNCLEAR, confidence=0.5)])
    # a distinctive word: digits could appear by chance in timestamps or UUIDs
    await graph_env.run("Mein Geheimnis ist Zebrakuchen")
    assert "Zebrakuchen" not in json.dumps([e.model_dump(mode="json") for e in graph_env.events()])


async def test_second_turn_resets_per_turn_fields(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.BENEFIT_HISTORY, confidence=0.9),
        AIMessage("", tool_calls=[{"name": "get_benefit_history", "args": {}, "id": "c1"}]),
        AIMessage("Antwort 1"),
        RouteDecision(intent=Intent.UNCLEAR, confidence=0.4),
    ])
    await graph_env.run("Meine Leistungen?")
    out = await graph_env.run("Hallo")
    assert out["answer"] == t("fallback.unclear") and out["tool_results"] == []
    assert len(out["messages"]) == 4


async def test_too_long_message_blocked(graph_env):
    out = await graph_env.run("a" * 2001)
    assert out["blocked"] and out["answer"] == t("validation.too_long")
    assert "input.validation.failed" in graph_env.event_types()


async def test_control_chars_stripped_before_model(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [RouteDecision(intent=Intent.UNCLEAR, confidence=0.5)])
    await graph_env.run("Hallo\x07 Welt")
    sent = graph_env.fakes[ModelRole.PRIVATE_DATA].calls[0]
    assert "\x07" not in str([m.content for m in sent])
