import pytest

from domain import Intent
from domain.care import CareSlots

pytestmark = pytest.mark.graph


async def test_router_stays_in_care_flow_for_answer(care_env):
    care_env.script_collect(CareSlots(support_need="Anziehen"), rag=False)
    await care_env.run("Hilfe beim Anziehen")
    care_env.route_model_says(Intent.UNCLEAR, 0.4)
    care_env.script_collect(CareSlots(care_role="relative", relation="Mutter"), rag=False)
    out = await care_env.run("Für meine Mutter")
    assert out["active_use_case"] == "care_guidance"
    assert out["care"]["slots"]["care_role"] == "relative"


async def test_router_switches_topic_mid_care_flow(care_env):
    care_env.script_collect(CareSlots(support_need="Anziehen"), rag=False)
    await care_env.run("Hilfe beim Anziehen")
    care_env.route_model_says(Intent.BENEFIT_HISTORY, 0.9)
    out = await care_env.run("Zeig mir lieber meine Leistungen von 2025")
    assert out["active_use_case"] == "benefit_history" and out["care"] == {}


async def test_low_confidence_switch_stays(care_env):
    care_env.script_collect(CareSlots(support_need="Anziehen"), rag=False)
    await care_env.run("Hilfe beim Anziehen")
    care_env.route_model_says(Intent.BENEFIT_HISTORY, 0.5)
    care_env.script_collect(CareSlots(care_role="self"), rag=False)
    out = await care_env.run("Für mich, habe auch Leistungen")
    assert out["active_use_case"] == "care_guidance"


async def test_route_appointment_intent(graph_env):
    from langchain_core.messages import AIMessage

    from agent_graphs.nodes.route_intent import USE_CASE_INTENTS, RouteDecision
    from agent_graphs.prompts import ROUTE_PROMPT
    from domain.texts import t
    from model_gateway import ModelRole

    graph_env.script(ModelRole.PRIVATE_DATA,
                     [RouteDecision(intent=Intent.APPOINTMENT_BOOKING, confidence=0.9),
                      AIMessage("Für welches Fachgebiet?")])
    out = await graph_env.run("Ich brauche einen Termin beim Hautarzt")
    assert out["intent"] == "appointment_booking"
    assert out["answer"] == "Für welches Fachgebiet?"
    assert out["active_use_case"] == "appointment_booking"
    assert out["answer"] != t("fallback.later_phase")
    assert "intent.appointment.detected" in graph_env.event_types()
    assert Intent.APPOINTMENT_BOOKING in USE_CASE_INTENTS
    later_line = next(line for line in ROUTE_PROMPT.splitlines() if "later_phase" in line)
    assert "appointment_booking" in ROUTE_PROMPT and "Termin" not in later_line
    assert "Termine buchen" not in t("fallback.later_phase")
