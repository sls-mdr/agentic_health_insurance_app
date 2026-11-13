import pytest
from langchain_core.messages import AIMessage

from domain import UseCase
from domain.texts import t

pytestmark = pytest.mark.graph

_n = iter(range(1000))


def call(name: str, args: dict) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"c{next(_n)}"}])


def bad_call() -> AIMessage:
    return call("get_benefit_history", {"start_date": "2025-12-31", "end_date": "2025-01-01"})


def good_call() -> AIMessage:
    return call("get_benefit_history", {"start_date": "2025-01-01", "end_date": "2025-12-31"})


async def test_invalid_call_retried_once_then_succeeds(agent_env):
    agent_env.script([bad_call(), good_call(), AIMessage("fertig")])
    out = await agent_env.run()
    assert not out.aborted and out.answer == "fertig" and agent_env.correction_messages() == 1


async def test_second_invalid_call_aborts(agent_env):
    agent_env.script([bad_call(), bad_call()])
    out = await agent_env.run()
    assert out.aborted and out.answer == t("errors.tool_failed")


async def test_disallowed_tool_is_denied(agent_env):
    agent_env.script([call("request_callback", {}), AIMessage("ok")])
    out = await agent_env.run(use_case=UseCase.BENEFIT_HISTORY)
    assert "security.tool.denied" in agent_env.event_types() and out.answer == "ok"


async def test_too_many_rounds_abort(agent_env):
    agent_env.script([good_call(), good_call(), good_call()])
    out = await agent_env.run()
    assert out.aborted and out.answer == t("errors.tool_failed")


async def test_timeout_never_retried(agent_env_slow_tool):
    agent_env_slow_tool.script([call("slow", {}), AIMessage("Zeitüberschreitung")])
    out = await agent_env_slow_tool.run()
    assert agent_env_slow_tool.slow_calls == 1 and out.tool_results[0].error_code == "timeout"
    assert out.answer == "Zeitüberschreitung"
