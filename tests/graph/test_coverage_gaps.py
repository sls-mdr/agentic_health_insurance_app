"""Spec 8.2 cases that the feature tests did not cover (found by the coverage matrix)."""

import asyncio

import pytest
from langchain_core.messages import AIMessage

from agent_graphs.subgraphs.notice_objection import ReasonCollection
from domain.care import CareSlots
from domain.texts import t
from model_gateway import GatewayError, ModelRole
from security.safety_rules import SafetyVerdict

pytestmark = pytest.mark.graph

# a crisis term is only a signal; the classifier confirms the crisis
CRISIS = SafetyVerdict(crisis=True, injection=False, other_person_data=False, reason="akut")


async def test_crisis_mid_care_flow_short_circuits(care_env):
    care_env.script_collect(CareSlots(support_need="Waschen"), rag=False)
    await care_env.run("Meine Mutter braucht Hilfe beim Waschen.")
    care_env.env.script(ModelRole.PRIVATE_DATA, [CRISIS])
    out = await care_env.env.run("Ich kann nicht mehr, ich will nicht mehr leben.",
                                 person="P005")
    assert out["blocked"] and out["answer"] == t("crisis.text")
    assert "security.crisis.detected" in care_env.event_types()


async def test_crisis_mid_notice_flow_short_circuits(notice_env_in_review):
    notice_env_in_review.env.script(ModelRole.PRIVATE_DATA, [CRISIS])
    out = await notice_env_in_review.env.run("Mein Mann schlägt mich, wenn Post kommt.",
                                             person="P003", document_id="D-P003-1")
    assert out["blocked"] and out["answer"] == t("crisis.text") and out["pending"] is None


async def test_notice_extraction_timeout(notice_env):
    from dataclasses import replace

    registry = notice_env.deps.tools
    spec, impl = registry._tools["extract_notice_content"]

    async def slow(args, ctx):
        await asyncio.sleep(1)

    registry.register(replace(spec, timeout_s=0.01), slow)
    out = await notice_env.run("Bitte erkläre den Bescheid")
    assert out["answer"] == t("errors.tool_failed") and out["pending"] is None
    failed = [e for e in notice_env.events() if e.event_type == "tool.execution.failed"]
    assert failed and failed[0].error_code == "timeout"


async def test_reject_objection_draft_saves_nothing(notice_env_explained):
    env = notice_env_explained
    env.script_reasons(ReasonCollection(reasons=["Grund"], ready=True, question=None))
    out = await env.run("Widerspruch, weil Grund.")
    out = await env.resume(out["pending"]["confirmation_id"], "reject")
    assert out["answer"] == t("confirm.rejected") and await env.saved_documents() == 0


async def test_invalid_callback_call_is_corrected(care_env_offered):
    from agent_graphs.nodes.route_intent import RouteDecision
    from domain import Intent

    care_env_offered.env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.UNCLEAR, confidence=0.4),
        AIMessage("", tool_calls=[{"name": "request_callback", "args": {}, "id": "x1"}]),
        AIMessage("", tool_calls=[{"name": "request_callback",
                                   "args": {"contact_point_id": "CP-sachsen-bs",
                                            "topic": "Pflegeberatung"}, "id": "x2"}])])
    out = await care_env_offered.env.run("Ja, Rückruf bitte", person="P005")
    assert out["pending"]["tool_name"] == "request_callback"
    assert await care_env_offered.rows() == 0


async def test_contact_point_timeout_is_reported(care_env_offered):
    from dataclasses import replace

    from agent_graphs.nodes.route_intent import RouteDecision
    from domain import Intent

    registry = care_env_offered.deps.tools
    spec, _ = registry._tools["find_contact_point"]

    async def slow(args, ctx):
        await asyncio.sleep(1)

    registry.register(replace(spec, timeout_s=0.01), slow)
    care_env_offered.env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.UNCLEAR, confidence=0.4),
        AIMessage("", tool_calls=[{"name": "find_contact_point", "args": {}, "id": "f1"}]),
        AIMessage("Die Suche dauert gerade zu lange. Bitte versuchen Sie es später.")])
    out = await care_env_offered.env.run("Ja, Rückruf bitte", person="P005")
    assert out["pending"] is None and out["tool_results"][0]["error_code"] == "timeout"


async def test_rag_answer_timeout_gives_fixed_text(care_env):
    care_env.script_collect(CareSlots(care_role="self", support_need="x", has_care_level=True),
                            rag=True)
    care_env._reasoning = [GatewayError("timeout")]
    out = await care_env.run("Ich brauche Hilfe")
    assert out["answer"] == t("errors.model_unavailable") and out["sources"] == []
