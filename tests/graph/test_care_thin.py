import pytest

from domain import Intent
from model_gateway import ModelRole

pytestmark = pytest.mark.graph


async def test_care_question_returns_sources_and_scrubs_name(graph_env_rag):
    graph_env_rag.route_to(Intent.CARE_GUIDANCE)
    out = await graph_env_rag.run("Ich bin Erika Muster. Welche Pflegeberatung gibt es?")
    assert out["sources"] and out["rag_trace"]["variants"]
    assert out["answer"].startswith("Pflegeberatung steht Ihnen zu")
    sent = graph_env_rag.messages_sent_to(ModelRole.CLOUD_STANDARD, ModelRole.CLOUD_REASONING)
    assert sent and all("Erika" not in str(m.content) and "Muster" not in str(m.content)
                        for m in sent)
    assert out["active_use_case"] == "care_guidance"


async def test_displayed_sources_are_the_cited_ones(graph_env_rag):
    graph_env_rag.route_to(Intent.CARE_GUIDANCE)
    out = await graph_env_rag.run("Was ist Pflegeberatung?")
    assert [s["number"] for s in out["sources"]] == [1]
