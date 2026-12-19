"""Care guidance offers to save profile facts (spec 9); saved only after confirmation."""

import re

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import select

from agent_graphs.nodes.route_intent import RouteDecision
from agent_graphs.tool_agent import tool_context
from appointments.models import TravelLeg
from appointments.tables import profile_fact
from domain import Intent, UseCase
from domain.care import CareSlots
from domain.texts import t
from model_gateway import ModelRole
from tests.graph.conftest import COMPLETE_SLOTS

pytestmark = pytest.mark.graph

OFFER_HEAD = t("profile.offer", fact="")[:25]


async def start(care_env, text="Meine Mutter braucht Hilfe beim Waschen. Ich habe kein Auto.",
                person="P101"):
    care_env.script_collect(CareSlots(**COMPLETE_SLOTS))
    return await care_env.run(text, person=person)


async def follow_up(care_env, text, person="P101"):
    return await care_env.run(text, person=person)


async def facts(env, person="P101"):
    async with env.session_factory() as s:
        return (await s.execute(select(profile_fact).where(
            profile_fact.c.person_id == person))).all()


async def test_fact_saved_only_after_confirmation(care_env):
    out = await start(care_env)
    assert t("care.offer_callback") in out["answer"] and OFFER_HEAD in out["answer"]
    assert "Sie haben kein Auto" in out["answer"] and "Ja, bitte merken" in out["answer"]
    assert out["answer"].index(t("care.offer_callback")) < out["answer"].index(OFFER_HEAD)
    assert await facts(care_env) == []

    out = await follow_up(care_env, "Ja, bitte merken")
    pending = out["pending"]
    assert pending["tool_name"] == "save_profile_fact"
    assert pending["args"] == {"key": "has_car", "value": "false", "expected": "__none__"}
    assert "Sie haben kein Auto" in pending["summary"] and pending["kind"] == "action"
    assert await facts(care_env) == []

    out = await care_env.resume(pending["confirmation_id"], "approve", person="P101")
    assert len(await facts(care_env)) == 1
    assert "Sie haben kein Auto" in out["answer"] and out["pending"] is None
    assert "profile.fact.saved" in care_env.event_types()


async def test_reject_saves_nothing(care_env):
    await start(care_env)
    out = await follow_up(care_env, "ja merken")
    out = await care_env.resume(out["pending"]["confirmation_id"], "reject", person="P101")
    assert await facts(care_env) == [] and out["answer"] == t("confirm.rejected")


async def test_known_fact_not_offered(care_env):
    await save_fact(care_env, "has_car", "false")
    out = await start(care_env)
    assert OFFER_HEAD not in out["answer"] and t("care.offer_callback") in out["answer"]
    assert "fact_candidate" not in out["care"]


async def test_master_data_value_counts_as_known(care_env):
    # P005 has no car in the master data: saying so is nothing new
    out = await start(care_env, "Meine Mutter braucht Hilfe. Ich habe kein Auto.", "P005")
    assert OFFER_HEAD not in out["answer"]


async def test_changed_value_is_offered_with_expected(care_env):
    await save_fact(care_env, "has_car", "true")
    out = await start(care_env)
    assert OFFER_HEAD in out["answer"]
    out = await follow_up(care_env, "Ja, bitte merken")
    assert out["pending"]["args"]["expected"] == "true"


async def test_no_fact_no_offer(care_env):
    out = await start(care_env, "Meine Mutter braucht Hilfe. Sie hat kein Auto.")
    assert OFFER_HEAD not in out["answer"] and "fact_candidate" not in out["care"]


async def test_callback_path_still_works_when_both_offers_open(care_env):
    await start(care_env)
    care_env.env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.UNCLEAR, confidence=0.4),
        AIMessage("", tool_calls=[{"name": "find_contact_point", "args": {}, "id": "f1"}]),
        AIMessage("", tool_calls=[{"name": "request_callback", "args": {
            "contact_point_id": "CP-hamburg-bs", "topic": "Pflegeberatung"}, "id": "r1"}])])
    out = await care_env.env.run("Ja, bitte rufen Sie mich an.", person="P101",
                                 conversation_id="conv-1")
    assert out["pending"]["tool_name"] == "request_callback"
    assert await facts(care_env) == []


async def test_negated_save_phrase_goes_to_callback_path(care_env):
    await start(care_env)
    care_env.env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.UNCLEAR, confidence=0.4), AIMessage("Alles klar.")])
    out = await care_env.env.run("Nein danke, bitte nichts speichern.", person="P101",
                                 conversation_id="conv-1")
    assert out["pending"] is None and await facts(care_env) == []


async def test_cloud_roles_never_see_fact_text(care_env):
    from model_gateway.policy import POLICIES

    before = set(POLICIES[UseCase.CARE_GUIDANCE].cloud_fields)
    await start(care_env, "Meine Mutter braucht Hilfe beim Waschen. Ich habe kein Auto.")
    sent = str([m.content for m in care_env.messages_sent_to(
        ModelRole.CLOUD_STANDARD, ModelRole.CLOUD_REASONING)])
    for secret in ("fact_candidate", "Ja, bitte merken", "save_profile_fact", "profile.offer"):
        assert secret not in sent
    assert not re.search(r"\bhas_car\b", sent)  # has_care_level is a different field
    assert set(POLICIES[UseCase.CARE_GUIDANCE].cloud_fields) == before
    assert "has_car" not in before


async def test_correction_with_save_phrase_saves_new_value(care_env):
    await start(care_env, "Meine Mutter braucht Hilfe. Rufen Sie mich vormittags an.")
    out = await follow_up(care_env, "Doch lieber nachmittags, rufen Sie mich nachmittags an, "
                                    "merken Sie sich das")
    assert out["pending"]["args"]["value"] == "afternoon"
    assert "nachmittags" in out["pending"]["summary"]
    assert await facts(care_env) == []


async def test_correction_to_known_value_saves_nothing(care_env):
    await start(care_env)  # offer has_car=false for P101 (master data: car)
    out = await follow_up(care_env, "Ich habe doch ein Auto, merken Sie sich das")
    assert out["pending"] is None and await facts(care_env) == []
    assert t("profile.known", fact="Sie haben ein Auto") == out["answer"]


async def test_callback_path_closes_fact_offer(care_env):
    await start(care_env)
    care_env.env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.UNCLEAR, confidence=0.4),
        AIMessage("", tool_calls=[{"name": "find_contact_point", "args": {}, "id": "f1"}]),
        AIMessage("", tool_calls=[{"name": "request_callback", "args": {
            "contact_point_id": "CP-hamburg-bs", "topic": "Pflegeberatung"}, "id": "r1"}])])
    out = await care_env.env.run("Ja, bitte rufen Sie mich an.", person="P101",
                                 conversation_id="conv-1")
    assert not out["care"].get("fact_offered")


async def save_fact(env, key, value, person="P101"):
    turn = env.new_turn(person, "seed")
    ctx = tool_context(turn, {"insured_person_id": person, "conversation_id": "seed"},
                       idempotency_key=f"seed-{key}-{value}")
    res = await env.deps.tools.execute(
        "save_profile_fact", {"key": key, "value": value, "expected": "__none__"}, ctx)
    assert res.status == "success"


class ModeStub:
    def __init__(self) -> None:
        self.modes: list[str] = []

    async def leg(self, origin, dest, mode, depart_at) -> TravelLeg:
        self.modes.append(mode)
        return TravelLeg(mode=mode, status="ok", duration_min=17)


async def test_fact_from_care_used_in_booking(care_env):
    stub = ModeStub()
    care_env.env.deps.travel = stub
    await start(care_env)  # P101: master data has_car=True
    out = await follow_up(care_env, "Ja, bitte merken")
    await care_env.resume(out["pending"]["confirmation_id"], "approve", person="P101")

    care_env.env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.APPOINTMENT_BOOKING, confidence=0.9),
        AIMessage("", tool_calls=[{"name": "calculate_travel_options", "args": {
            "start": "home", "practice_ids": ["PR-GP-01", "PR-GP-02"]}, "id": "c1"}])])
    out = await care_env.env.run("Wie komme ich zu den Praxen?", person="P101",
                                 conversation_id="conv-2")
    care_env.env.script(ModelRole.PRIVATE_DATA, [AIMessage("Mit Bus und Bahn 17 min.")])
    await care_env.env.resume(out["pending"]["confirmation_id"], "approve", person="P101",
                              conversation_id="conv-2")
    assert stub.modes and "car" not in stub.modes
