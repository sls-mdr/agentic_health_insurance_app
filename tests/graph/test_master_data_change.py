import asyncio
from dataclasses import replace

import pytest

from agent_graphs.nodes.route_intent import RouteDecision
from agent_graphs.subgraphs.master_data_change import MasterDataExtraction
from data_access import MasterDataRepository
from domain import Intent
from domain.master_data import MasterDataField
from domain.texts import t
from model_gateway import GatewayError, ModelRole
from security.safety_rules import SafetyVerdict
from tests.fakes import FakeKnowledgeStore
from tests.support.graph_env import script_care_rag
from tool_contracts import ToolError

pytestmark = pytest.mark.graph

OLD = {"street": "Lindenstraße 4", "postal_code": "10115", "city": "Berlin"}
NEW = {"street": "Rosenweg 8", "postal_code": "04109", "city": "Leipzig"}
MOVE = "Ich bin umgezogen: Rosenweg 8, 04109 Leipzig."


async def say(env, text: str, **extraction) -> dict:
    env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.MASTER_DATA_CHANGE, confidence=0.9),
        MasterDataExtraction(**extraction)])
    return await env.run(text)


async def current(env, field: str = "address") -> dict[str, str]:
    async with env.session_factory() as s:
        return (await MasterDataRepository(s).current("P001"))[MasterDataField(field)]


async def test_comparison_then_confirmed_change(graph_env):
    out = await say(graph_env, MOVE, field="address", **NEW)
    assert out["pending"]["tool_name"] == "update_master_data"
    assert out["pending"]["data"]["comparison"][0] == {
        "Angabe": "Straße und Hausnummer", "Bisher": "Lindenstraße 4", "Neu": "Rosenweg 8"}
    assert out["pending"]["data"]["effect"]
    assert await current(graph_env) == OLD  # nothing changes before the confirmation
    out = await graph_env.resume(out["pending"]["confirmation_id"], "approve")
    assert await current(graph_env) == NEW
    assert out["answer"] == t("master_data.changed", field="Adresse")
    expected = ["customer.message.received", "intent.master_data_change.detected",
                "master_data.current.loaded", "master_data.validation.completed",
                "action.confirmation.requested", "action.confirmation.granted",
                "master_data.change.requested", "master_data.changed",
                "assistant.response.sent"]
    assert [x for x in graph_env.event_types() if x in expected] == expected
    assert graph_env.causation_is_linear()
    assert len({e.correlation_id for e in graph_env.events()}) == 1


async def test_no_address_in_any_event(graph_env):
    out = await say(graph_env, MOVE, field="address", **NEW)
    await graph_env.resume(out["pending"]["confirmation_id"], "approve")
    # only text fields: random ids and timestamps could contain the digits of a postal code
    dump = "".join(f"{e.payload}{e.summary}" for e in graph_env.events())
    assert not any(v in dump for v in [*OLD.values(), *NEW.values()])


async def test_confirmation_event_never_carries_the_summary_text(graph_env):
    # the summary is free text for the person and may name them, an address or a topic
    await say(graph_env, MOVE, field="address", **NEW)
    assert set(graph_env.event("action.confirmation.requested").payload) == {"kind", "tool_name"}


async def test_gender_entry_can_be_changed(graph_env):
    out = await say(graph_env, "Mein Geschlechtseintrag ist jetzt divers.",
                    field="gender_entry", value="divers")
    out = await graph_env.resume(out["pending"]["confirmation_id"], "approve")
    assert await current(graph_env, "gender_entry") == {"value": "divers"}
    dump = "".join(f"{e.payload}{e.summary}" for e in graph_env.events())
    assert "divers" not in dump and "männlich" not in dump


async def test_other_persons_move_never_changes_own_address(graph_env):
    out = await say(graph_env, "Meine Mutter ist umgezogen: Rosenweg 8, 04109 Leipzig.",
                    field="address", for_other_person=True, **NEW)
    assert out["pending"] is None and out["answer"] == t("master_data.other_person")
    assert await current(graph_env) == OLD


async def test_missing_part_is_named_and_completed(graph_env):
    out = await say(graph_env, "Ich wohne jetzt im Rosenweg 8 in Leipzig.", field="address",
                    street="Rosenweg 8", city="Leipzig")
    assert "Postleitzahl" in out["answer"] and out["awaiting_input"]
    out = await say(graph_env, "04109", postal_code="04109")
    assert out["pending"]["args"]["proposed"] == NEW


async def test_rejected_draft_is_not_reused(graph_env):
    out = await say(graph_env, MOVE, field="address", **NEW)
    await graph_env.resume(out["pending"]["confirmation_id"], "reject")
    assert await current(graph_env) == OLD
    out = await say(graph_env, "Meine neue Straße ist der Birkenweg 3.", field="address",
                    street="Birkenweg 3")
    assert out["pending"] is None and "Postleitzahl" in out["answer"]


async def test_new_field_drops_the_old_draft(graph_env):
    await say(graph_env, "Ich wohne jetzt im Rosenweg 8.", field="address", street="Rosenweg 8")
    out = await say(graph_env, "Erst den Geschlechtseintrag.", field="gender_entry")
    assert out["master_data"] == {"field": "gender_entry", "proposed": {}}


async def test_status_change_explains_next_step(graph_env):
    out = await say(graph_env, "Ich bin jetzt familienversichert.", field="insurance_status",
                    value="familienversichert")
    assert out["pending"] is None and out["answer"] == t("master_data.code.proof_required")


@pytest.mark.parametrize(("patch", "code"), [
    ({"postal_code": "99999"}, "postal_code_not_supported"),
    ({"postal_code": "4109"}, "postal_code_format"),
    (OLD, "unchanged"),
])
async def test_problem_is_explained(graph_env, patch, code):
    out = await say(graph_env, MOVE, field="address", **(NEW | patch))
    assert out["pending"] is None and out["answer"] == t(f"master_data.code.{code}")


async def test_question_shows_stored_values(graph_env):
    out = await say(graph_env, "Welche Stammdaten sind gespeichert?")
    assert out["answer"] == t("master_data.ask_field") and out["pending"] is None
    assert out["tool_results"][0]["facts"]["values"]["address"] == OLD


async def test_change_can_be_cancelled(graph_env):
    await say(graph_env, "Ich bin umgezogen.", field="address")
    out = await say(graph_env, "Doch nicht.", cancel=True)
    assert out["answer"] == t("confirm.rejected")
    assert out["master_data"] == {} and not out["awaiting_input"]


async def test_stale_value_is_explained(graph_env):
    out = await say(graph_env, MOVE, field="address", **NEW)
    async with graph_env.session_factory() as s:
        home = await MasterDataRepository(s)._home("P001")
        home.street = "Andere Straße 1"
        await s.commit()
    out = await graph_env.resume(out["pending"]["confirmation_id"], "approve")
    assert out["answer"] == t("master_data.stale")
    assert (await current(graph_env))["street"] == "Andere Straße 1"


async def ask_about_care(env) -> str:
    """Switch to the care flow; returns everything its cloud models received."""
    script_care_rag(env)
    env.deps.store = FakeKnowledgeStore()
    env.route_to(Intent.CARE_GUIDANCE)
    await env.run("Was ist Pflegeberatung?")
    sent = env.messages_sent_to(ModelRole.CLOUD_STANDARD, ModelRole.CLOUD_REASONING)
    return "".join(str(m.content) for m in sent)


async def test_address_message_never_reaches_cloud_models(graph_env):
    await say(graph_env, MOVE, field="address", **NEW)
    sent = await ask_about_care(graph_env)
    assert "Was ist Pflegeberatung?" in sent
    assert not any(v in sent for v in NEW.values())


async def test_address_stays_private_when_the_model_call_fails(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.MASTER_DATA_CHANGE, confidence=0.9),
        GatewayError("timeout")])
    out = await graph_env.run(MOVE)
    assert out["answer"] == t("errors.model_unavailable") and out["pending"] is None
    assert "Rosenweg" not in await ask_about_care(graph_env)


@pytest.mark.parametrize("outputs", [
    [SafetyVerdict(crisis=False, injection=False, other_person_data=True, reason="x")],
    [GatewayError("timeout")],
    [RouteDecision(intent=Intent.UNCLEAR, confidence=0.3)],
], ids=["blocked_by_safety", "router_failed", "unclear_intent"])
async def test_address_outside_the_flow_never_reaches_cloud_models(graph_env, outputs):
    graph_env.script(ModelRole.PRIVATE_DATA, outputs)
    out = await graph_env.run("Rosenweg 8, 04109 Leipzig")
    assert out["pending"] is None
    sent = await ask_about_care(graph_env)
    assert "Was ist Pflegeberatung?" in sent and "Rosenweg" not in sent


async def test_old_address_stays_masked_after_a_change(graph_env):
    script_care_rag(graph_env)
    graph_env.deps.store = FakeKnowledgeStore()
    graph_env.route_to(Intent.CARE_GUIDANCE)
    await graph_env.run("Ich wohne in der Lindenstraße 4 und brauche Hilfe beim Waschen.")
    out = await say(graph_env, MOVE, field="address", **NEW)
    await graph_env.resume(out["pending"]["confirmation_id"], "approve")
    sent = await ask_about_care(graph_env)
    assert "[ADRESSE]" in sent and "Lindenstraße" not in sent


async def test_house_number_reply_completes_the_street(graph_env):
    out = await say(graph_env, "Ich wohne jetzt im Rosenweg, 04109 Leipzig.", field="address",
                    street="Rosenweg", postal_code="04109", city="Leipzig")
    assert "Hausnummer" in out["answer"]
    out = await say(graph_env, "8", street="8")
    assert out["pending"]["args"]["proposed"] == NEW


async def test_invalid_tool_arguments_give_fixed_text(graph_env):
    spec, _ = graph_env.deps.tools._tools["validate_master_data_change"]

    async def invalid(args, ctx):
        raise ToolError("invalid_arguments")

    graph_env.deps.tools.register(spec, invalid)
    out = await say(graph_env, MOVE, field="address", **NEW)
    assert out["answer"] == t("errors.tool_failed") and out["pending"] is None


async def test_tool_timeout_gives_fixed_text(graph_env):
    spec, _ = graph_env.deps.tools._tools["get_insured_profile"]

    async def slow(args, ctx):
        await asyncio.sleep(1)

    graph_env.deps.tools.register(replace(spec, timeout_s=0.01), slow)
    out = await say(graph_env, MOVE, field="address", **NEW)
    assert out["answer"] == t("errors.tool_failed") and out["pending"] is None
    assert await current(graph_env) == OLD


async def test_crisis_mid_change_short_circuits(graph_env):
    await say(graph_env, "Ich bin umgezogen.", field="address")
    graph_env.script(ModelRole.PRIVATE_DATA, [SafetyVerdict(
        crisis=True, injection=False, other_person_data=False, reason="akut")])
    out = await graph_env.run("Ich will nicht mehr leben.")
    assert out["blocked"] and out["answer"] == t("crisis.text") and out["pending"] is None
