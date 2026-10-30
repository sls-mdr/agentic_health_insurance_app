import pytest

from domain.texts import t

pytestmark = pytest.mark.graph


async def test_side_effect_waits_for_confirmation(graph_env_with_echo):
    env = graph_env_with_echo
    out = await env.run("Bitte ausführen")
    assert out["pending"]["tool_name"] == "echo_side_effect" and env.echo_calls == 0
    out = await env.resume(out["pending"]["confirmation_id"], "approve")
    assert env.echo_calls == 1 and out["pending"] is None
    assert env.event_types()[-4:-1] == ["action.confirmation.granted",
                                        "tool.execution.requested", "tool.execution.completed"]
    assert out["answer"] == t("confirm.done")


async def test_reject_does_not_execute(graph_env_with_echo):
    out = await graph_env_with_echo.run("Bitte ausführen")
    out = await graph_env_with_echo.resume(out["pending"]["confirmation_id"], "reject")
    assert graph_env_with_echo.echo_calls == 0 and out["answer"] == t("confirm.rejected")
    assert "action.confirmation.rejected" in graph_env_with_echo.event_types()


async def test_stale_confirmation_id_is_rejected(graph_env_with_echo):
    await graph_env_with_echo.run("Bitte ausführen")
    out = await graph_env_with_echo.resume("other-id", "approve")
    assert graph_env_with_echo.echo_calls == 0 and out["answer"] == t("confirm.stale")


async def test_requested_event_emitted_once_across_resume(graph_env_with_echo):
    out = await graph_env_with_echo.run("Bitte ausführen")
    await graph_env_with_echo.resume(out["pending"]["confirmation_id"], "approve")
    assert graph_env_with_echo.event_types().count("action.confirmation.requested") == 1


async def test_causation_continues_after_resume(graph_env_with_echo):
    out = await graph_env_with_echo.run("Bitte ausführen")
    await graph_env_with_echo.resume(out["pending"]["confirmation_id"], "approve")
    granted = graph_env_with_echo.event("action.confirmation.granted")
    requested = graph_env_with_echo.event("action.confirmation.requested")
    assert granted.causation_id == requested.event_id
    assert granted.correlation_id == requested.correlation_id


async def test_new_message_drops_pending(graph_env_with_echo):
    from agent_graphs.nodes.route_intent import RouteDecision
    from domain import Intent
    from model_gateway import ModelRole
    from tests.support.echo_tool import echo_script

    graph_env_with_echo.script(ModelRole.PRIVATE_DATA, [
        *echo_script(), RouteDecision(intent=Intent.UNCLEAR, confidence=0.3)])
    await graph_env_with_echo.run("Bitte ausführen")
    out = await graph_env_with_echo.run("Doch nicht, hallo")
    assert out["pending"] is None and graph_env_with_echo.echo_calls == 0
