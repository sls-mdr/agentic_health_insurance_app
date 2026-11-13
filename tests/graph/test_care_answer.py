import pytest

from domain.texts import t
from model_gateway import ModelRole

pytestmark = pytest.mark.graph


async def test_answer_has_three_sections_and_sources(care_env_complete_slots):
    out = await care_env_complete_slots.run(
        "Für meine Mutter, sie braucht Hilfe beim Waschen, keinen Pflegegrad.")
    assert all(h in out["answer"] for h in ("### Informationen", "### Offene Fragen",
                                            "### Nächste Schritte"))
    assert out["sources"] and t("care.offer_callback") in out["answer"]
    assert out["tool_results"][0]["tool_name"] == "derive_next_steps"
    keys = [s["key"] for s in out["tool_results"][0]["facts"]["steps"]]
    assert keys[:3] == ["pflegeberatung", "pflegegrad_beantragen", "rolle_klaeren"]
    assert out["care"]["callback_offered"] and out["awaiting_input"]
    types = care_env_complete_slots.event_types()
    assert "care.knowledge.retrieved" in types and "care.next_steps.created" in types


async def test_reasoning_model_gets_no_identifiers(care_env_complete_slots):
    await care_env_complete_slots.run(
        "Ich bin Erika Muster, A123456789. Meine Mutter braucht Hilfe.")
    sent = care_env_complete_slots.messages_sent_to(ModelRole.CLOUD_REASONING,
                                                    ModelRole.CLOUD_STANDARD)
    assert not any(x in str([m.content for m in sent])
                   for x in ("Erika", "Muster", "A123456789", "P005", "Leipzig"))


async def test_region_and_steps_reach_reasoning_model(care_env_complete_slots):
    await care_env_complete_slots.run("Meine Mutter braucht Hilfe.")
    sent = str([m.content for m in care_env_complete_slots.messages_sent_to(
        ModelRole.CLOUD_REASONING)])
    assert "Sachsen" in sent and "pflegegrad_beantragen" in sent


async def test_insufficient_falls_back_to_rule_steps(care_env):
    from agent_graphs.subgraphs.care_guidance import CareExtraction
    from domain.care import CareSlots
    from rag.graph import ContextGrade, QueryVariants

    care_env._cloud_std = [CareExtraction(slots=CareSlots(care_role="self", support_need="x",
                                                          has_care_level=True)),
                           QueryVariants(variants=["a", "b", "c"]),
                           ContextGrade(sufficient=False, reason="nein")]
    out = await care_env.run("Ich brauche Hilfe")
    assert out["answer"].startswith(t("rag.insufficient"))
    assert t("care.step.pflegeberatung.title") in out["answer"]
