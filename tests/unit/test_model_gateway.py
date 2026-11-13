import pytest
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel

from model_gateway import ModelGateway, ModelRegistry, ModelRole, UsageRecord
from tests.fakes import FakeChatModel, scripted_factory

pytestmark = pytest.mark.unit


def test_private_spec_sends_zdr(settings_stub):
    spec = ModelRegistry(settings_stub).spec(ModelRole.PRIVATE_DATA)
    assert spec.provider_prefs == {"zdr": True, "data_collection": "deny"}


async def test_complete_records_usage(settings_stub):
    fake = FakeChatModel([AIMessage(
        "ok", usage_metadata={"input_tokens": 10, "output_tokens": 2, "total_tokens": 12},
        response_metadata={"token_usage": {"cost": 0.0001}},
    )])
    gw = ModelGateway(ModelRegistry(settings_stub),
                      scripted_factory({ModelRole.PRIVATE_DATA: fake}))
    usage: list[UsageRecord] = []
    msg = await gw.complete(ModelRole.PRIVATE_DATA, [HumanMessage("hi")], purpose="answer",
                            usage=usage)
    assert msg.content == "ok" and usage[0].prompt_tokens == 10 and usage[0].cost_usd == 0.0001


async def test_structured_returns_parsed(settings_stub):
    class Out(BaseModel):
        x: int

    fake = FakeChatModel([Out(x=3)])
    gw = ModelGateway(ModelRegistry(settings_stub),
                      scripted_factory({ModelRole.PRIVATE_DATA: fake}))
    out = await gw.structured(ModelRole.PRIVATE_DATA, Out, [], purpose="route", usage=[])
    assert out.x == 3
