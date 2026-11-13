import pytest
from langchain_core.messages import HumanMessage

from app_settings import Settings
from model_gateway import ModelGateway, ModelRegistry, ModelRole, openrouter_chat_factory

pytestmark = pytest.mark.e2e


async def test_private_route_live_call_reports_cost():
    settings = Settings()
    gw = ModelGateway(ModelRegistry(settings), openrouter_chat_factory(settings))
    usage = []
    msg = await gw.complete(ModelRole.PRIVATE_DATA, [HumanMessage("Sag nur: Hallo")],
                            purpose="answer", usage=usage)
    assert str(msg.content).strip()
    assert usage[0].cost_usd is not None
