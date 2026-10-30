from collections import deque

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from model_gateway import ModelGateway, ModelRegistry, ModelRole
from tests.fakes import FakeChatModel

pytestmark = pytest.mark.unit


async def test_gateway_captures_only_cloud_roles(settings_stub):
    fakes = {ModelRole.PRIVATE_DATA: FakeChatModel([AIMessage("p")]),
             ModelRole.CLOUD_STANDARD: FakeChatModel([AIMessage("c")])}
    buffer: deque = deque(maxlen=10)
    gw = ModelGateway(ModelRegistry(settings_stub), lambda spec: fakes[spec.role],
                      capture=buffer)
    turn_gw = gw.with_usage_hook(lambda r: _noop())
    await turn_gw.complete(ModelRole.PRIVATE_DATA, [HumanMessage("privat")], purpose="answer",
                           usage=[])
    await turn_gw.complete(ModelRole.CLOUD_STANDARD, [HumanMessage("wolke")],
                           purpose="rag_translate", usage=[])
    assert len(buffer) == 1 and "wolke" in buffer[0]["text"]
    assert buffer[0]["role"] == "CLOUD_STANDARD"


async def _noop():
    return None
