import pytest
from langchain_core.messages import HumanMessage

pytestmark = pytest.mark.e2e


async def test_openrouter_chat_and_embeddings(settings):
    from model_gateway import ModelRegistry, ModelRole, openrouter_chat_factory
    from model_gateway.embeddings import make_embeddings

    chat = openrouter_chat_factory(settings)(ModelRegistry(settings).spec(
        ModelRole.CLOUD_STANDARD))
    msg = await chat.ainvoke([HumanMessage("Antworte nur mit: ok")])
    assert str(msg.content).strip()
    vector = await make_embeddings(settings).aembed_query("Pflegeberatung")
    assert len(vector) > 100
