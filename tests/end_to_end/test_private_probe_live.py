import pytest

from app_settings import Settings
from model_gateway import ModelRegistry, openrouter_chat_factory
from model_gateway.probe import probe_private_route

pytestmark = pytest.mark.e2e


async def test_private_route_probe_live():
    settings = Settings()
    result = await probe_private_route(ModelRegistry(settings), openrouter_chat_factory(settings))
    assert result in ("zdr", "no_training_only")
