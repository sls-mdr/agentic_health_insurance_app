import pytest
from langchain_core.messages import AIMessage

from domain.texts import t
from model_gateway import GatewayError

pytestmark = pytest.mark.graph


async def test_missing_period_asks_once_without_tool(benefit_env):
    benefit_env.script_answer(AIMessage("Für welchen Zeitraum möchten Sie Ihre Leistungen sehen: "
                                        "dieses Jahr, letztes Jahr oder einen anderen Zeitraum?"))
    out = await benefit_env.run("Zeig mir meine Leistungen")
    assert out["tool_results"] == [] and out["awaiting_input"]
    assert "model.private.response.created" not in benefit_env.event_types()


async def test_empty_period_fixed_text(benefit_env_p002):
    benefit_env_p002.script_tool_call({"start_date": "2026-01-01", "end_date": "2026-10-30"},
                                      then="Keine Daten.")
    out = await benefit_env_p002.run("Meine Leistungen 2026")
    assert out["answer"] == t("benefits.none_in_period", start="01.01.2026", end="30.10.2026")
    assert not out["awaiting_input"]


async def test_model_failure_shows_no_partial_table(benefit_env):
    benefit_env.script_tool_call({"start_date": "2025-01-01", "end_date": "2025-12-31"},
                                 then=GatewayError("unavailable"))
    out = await benefit_env.run("Leistungen 2025")
    assert out["tool_results"] == [] and out["answer"] == t("errors.model_unavailable")


async def test_tool_error_shows_no_table(benefit_env):
    benefit_env.script_tool_call({"start_date": "2010-01-01"}, then="Das ging nicht.")
    out = await benefit_env.run("Leistungen seit 2010")
    assert out["tool_results"] == [] and out["answer"] == t("errors.tool_failed")


async def test_successful_answer_keeps_table_and_event(benefit_env):
    benefit_env.script_tool_call({"start_date": "2025-01-01", "end_date": "2025-12-31"},
                                 then="2025 hatten Sie mehrere Leistungen.")
    out = await benefit_env.run("Leistungen 2025")
    assert out["tool_results"][0]["facts"]["table"]
    assert "model.private.response.created" in benefit_env.event_types()


async def test_relative_period_uses_today(benefit_env):
    await benefit_env.run("Was hatte ich letztes Jahr?")
    assert "2026-10-30" in benefit_env.system_prompt_sent()
