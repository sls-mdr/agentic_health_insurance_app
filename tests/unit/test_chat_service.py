import pytest
from sqlalchemy import select

from data_access.models import Message
from orchestrator_api.contracts import ChatRequest
from orchestrator_api.state import AppState
from tests.contract.conftest import benefit_script
from tests.support.graph_env import TODAY, GraphEnv

pytestmark = pytest.mark.unit


@pytest.fixture
async def state(settings_stub):
    env = await GraphEnv.create(settings_stub)
    yield AppState.from_graph_env(env, today=lambda: TODAY), env
    await env.close()


async def test_turn_is_stored_in_postgres_not_kafka(state):
    app_state, env = state
    from model_gateway import ModelRole

    env.script(ModelRole.PRIVATE_DATA, benefit_script())
    info = await app_state.chat_service.create_session("P001")
    lines = [line async for line in app_state.chat_service.stream_message(
        ChatRequest(session_id=info.session_id, insured_person_id="P001",
                    message="Welche Behandlungen hatte ich 2025?"))]
    assert lines[-1]["type"] == "final"
    async with env.session_factory() as s:
        rows = (await s.scalars(select(Message).order_by(Message.id))).all()
    assert [r.role for r in rows] == ["user", "assistant"]
    assert rows[0].content == "Welche Behandlungen hatte ich 2025?"
    assert rows[1].response_json["answer"] == "2025 hatten Sie mehrere Behandlungen."
    assert "Welche Behandlungen" not in str([e.model_dump() for e in env.events()])


async def test_unexpected_exception_yields_error_line(state):
    app_state, env = state
    info = await app_state.chat_service.create_session("P001")
    # no scripted outputs → the fake model raises inside the graph
    lines = [line async for line in app_state.chat_service.stream_message(
        ChatRequest(session_id=info.session_id, insured_person_id="P001", message="Hallo"))]
    assert lines[-1]["type"] == "error" and lines[-1]["code"] == "internal"
