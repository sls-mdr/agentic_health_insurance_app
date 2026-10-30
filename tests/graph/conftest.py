import pytest

from tests.support.graph_env import GraphEnv


@pytest.fixture
async def graph_env(settings_stub):
    env = await GraphEnv.create(settings_stub)
    yield env
    await env.close()


@pytest.fixture
async def graph_env_with_echo(graph_env, monkeypatch):
    from model_gateway import ModelRole
    from tests.support.echo_tool import echo_script, install_echo

    install_echo(graph_env, monkeypatch)
    graph_env.script(ModelRole.PRIVATE_DATA, echo_script())
    return graph_env
