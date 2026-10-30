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
    assert not out["awaiting_input"]


async def test_low_confidence_switch_stays(care_env):
    care_env.script_collect(CareSlots(support_need="Anziehen"), rag=False)
    await care_env.run("Hilfe beim Anziehen")
    care_env.route_model_says(Intent.BENEFIT_HISTORY, 0.5)
    care_env.script_collect(CareSlots(care_role="self"), rag=False)
    out = await care_env.run("Für mich, habe auch Leistungen")
    assert out["active_use_case"] == "care_guidance"
