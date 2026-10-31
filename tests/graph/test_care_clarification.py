import pytest

from domain.care import CareSlots
from domain.texts import t

pytestmark = pytest.mark.graph


async def test_asks_for_role_first(care_env):
    care_env.script_collect(CareSlots(support_need="Hilfe beim Anziehen"), rag=False)
    out = await care_env.run("Es geht um Hilfe beim Anziehen.")
    assert out["answer"] == t("care.ask.care_role") and out["awaiting_input"]
    assert out["care"]["asked"] == ["care_role"]


async def test_slots_merge_across_turns_and_events(care_env):
    care_env.script_collect(CareSlots(support_need="Anziehen"), rag=False)
    await care_env.run("Hilfe beim Anziehen")
    care_env.script_collect(CareSlots(care_role="self"), rag=False)
    out = await care_env.run("Für mich selbst")
    assert out["care"]["slots"]["support_need"] == "Anziehen"
    assert out["answer"] == t("care.ask.has_care_level")
    assert care_env.event_types().count("care.role.clarified") == 1


async def test_collect_sees_no_identifiers(care_env):
    from model_gateway import ModelRole

    care_env.script_collect(CareSlots(), rag=False)
    await care_env.run("Ich bin Erika Muster, A123456789, und brauche Hilfe.")
    sent = care_env.messages_sent_to(ModelRole.CLOUD_STANDARD)
    assert sent and not any(x in str(m.content) for m in sent
                            for x in ("Erika", "Muster", "A123456789"))


async def test_relatives_names_do_not_reach_cloud(care_env):
    from model_gateway import ModelRole

    care_env.script_collect(CareSlots(), rag=False)
    await care_env.run("Meine Mutter Hildegard braucht Hilfe, sie ist 85.")
    sent = care_env.messages_sent_to(ModelRole.CLOUD_STANDARD)
    assert sent and not any("Hildegard" in str(m.content) for m in sent)
