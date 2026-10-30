import pytest

from tests.support.graph_env import GraphEnv


@pytest.fixture
async def graph_env(settings_stub):
    env = await GraphEnv.create(settings_stub)
    yield env
    await env.close()
