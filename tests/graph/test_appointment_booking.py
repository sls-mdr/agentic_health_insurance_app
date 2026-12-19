"""Appointment booking subgraph: four confirmations, travel consent, language (Story 3)."""

import json
import re
from datetime import date

import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from sqlalchemy import func, select

from agent_graphs.nodes.route_intent import RouteDecision
from agent_graphs.prompts import with_rules
from agent_graphs.subgraphs.appointment_booking import (
    COMPLETED_INSTRUCTION,
    MAX_RECORD_SLOTS,
    data_message,
    update_record,
)
from agent_graphs.tool_agent import tool_context
from appointments.models import TravelLeg
from appointments.prompts import system_prompt
from appointments.slots import generate_slots
from appointments.tables import appointment_booking
from appointments.texts import tt
from domain import Intent
from domain.texts import t
from model_gateway import GatewayError, ModelRole

pytestmark = pytest.mark.graph

MONDAY = date(2026, 11, 2)
SLOT = generate_slots("PR-GP-01", MONDAY)[0].id
PRACTICES = ["PR-GP-01", "PR-GP-02"]


def call(name: str, args: dict, call_id: str = "c1") -> AIMessage:
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": call_id}])


class StubTravel:
    def __init__(self, status: str = "ok") -> None:
        self.calls = 0
        self.status = status

    async def leg(self, origin, dest, mode, depart_at) -> TravelLeg:
        self.calls += 1
        if self.status != "ok":
            return TravelLeg(mode=mode, status="unavailable")
        return TravelLeg(mode=mode, status="ok", duration_min=17)


class AppointmentEnv:
    def __init__(self, env, travel: StubTravel) -> None:
        self.env = env
        self.travel = travel
        env.deps.travel = travel

    async def run(self, text: str, *outputs, person: str = "P101",
                  conversation_id: str = "conv-1", intent=Intent.APPOINTMENT_BOOKING,
                  confidence: float = 0.9) -> dict:
        self.env.script(ModelRole.PRIVATE_DATA,
                        [RouteDecision(intent=intent, confidence=confidence), *outputs])
        return await self.env.run(text, person=person, conversation_id=conversation_id)

    async def resume(self, out: dict, decision: str, *outputs, person: str = "P101",
                     conversation_id: str = "conv-1") -> dict:
        self.env.script(ModelRole.PRIVATE_DATA, list(outputs))
        return await self.env.resume(out["pending"]["confirmation_id"], decision,
                                     person=person, conversation_id=conversation_id)

    async def bookings(self) -> int:
        async with self.env.session_factory() as s:
            return int(await s.scalar(select(func.count()).select_from(appointment_booking)))

    def private_calls(self):
        return self.env.fakes[ModelRole.PRIVATE_DATA].calls

    def __getattr__(self, name):
        return getattr(self.env, name)


@pytest.fixture
async def appt(graph_env):
    return AppointmentEnv(graph_env, StubTravel())


@pytest.fixture
async def appt_travel_down(graph_env):
    return AppointmentEnv(graph_env, StubTravel(status="down"))


async def test_no_booking_without_confirmation(appt):
    out = await appt.run("Bitte buchen Sie den Termin am Montag",
                         call("book_appointment", {"slot_id": SLOT}))
    pending = out["pending"]
    assert pending["tool_name"] == "book_appointment"
    assert pending["data"]["confirmation"] == "booking"
    assert pending["data"]["return_to"] == "appointment_booking"
    assert "Soll ich diesen Termin buchen?" in pending["summary"]
    assert out["answer"].startswith(t("confirm.question"))
    assert await appt.bookings() == 0
    assert out["active_use_case"] == "appointment_booking"


async def test_booking_after_approve_is_idempotent(appt):
    out = await appt.run("Bitte buchen Sie den Termin am Montag",
                         call("book_appointment", {"slot_id": SLOT}))
    cid = out["pending"]["confirmation_id"]
    out = await appt.resume(out, "approve", AIMessage("Kann ich sonst noch helfen?"))
    assert await appt.bookings() == 1
    assert "ist gebucht" in out["answer"] and "Kann ich sonst noch helfen?" in out["answer"]
    assert out["pending"] is None and out["awaiting_input"] is False
    # the same confirmation arriving again returns the existing booking
    turn = appt.new_turn("P101", "conv-1")
    ctx = tool_context(turn, {"insured_person_id": "P101", "conversation_id": "conv-1"},
                       idempotency_key=cid)
    again = await appt.deps.tools.execute("book_appointment", {"slot_id": SLOT}, ctx)
    assert again.facts["status"] == "already_booked"
    assert await appt.bookings() == 1


async def test_travel_needs_consent_once_per_start(appt):
    travel_call = call("calculate_travel_options", {"start": "home", "practice_ids": PRACTICES})
    out = await appt.run("Wie lange brauche ich zu den Praxen?", travel_call)
    pending = out["pending"]
    assert pending["data"]["confirmation"] == "external_transfer"
    assert pending["data"]["start"] == "home"
    assert "Transitous, OSRM" in pending["summary"] and " 2 " in pending["summary"]
    assert re.search(r"\d+\.\d{3}, \d+\.\d{3}", pending["summary"])  # rounded coordinates
    assert appt.travel.calls == 0

    out = await appt.resume(out, "approve", AIMessage("Mit Bus und Bahn sind es 17 min."))
    assert appt.travel.calls > 0 and "17 min" in out["answer"]
    assert out["appointment"]["travel_consent"]["home"] is True
    assert any(r["tool_name"] == "calculate_travel_options" for r in out["tool_results"])
    last_input = appt.private_calls()[-1]
    data = [m for m in last_input if isinstance(m, HumanMessage)
            and str(m.content).startswith("<facts>")]
    assert data and '"confirmed_action"' in str(data[-1].content)
    assert "calculate_travel_options" in str(data[-1].content)
    assert not any('"confirmed_action":' in str(m.content) for m in last_input
                   if isinstance(m, SystemMessage))
    assert COMPLETED_INSTRUCTION in str(last_input[0].content)

    calls_before = appt.travel.calls
    out = await appt.run("Und noch einmal bitte", travel_call,
                         AIMessage("Weiterhin 17 min."))
    assert out["pending"] is None and appt.travel.calls > calls_before
    assert out["answer"] == "Weiterhin 17 min."

    # the other start needs its own consent
    out = await appt.run("Und von der Arbeit?", call(
        "calculate_travel_options", {"start": "work", "practice_ids": PRACTICES}))
    assert out["pending"]["data"]["start"] == "work"


async def test_reject_transfer_means_no_external_call(appt):
    out = await appt.run("Wie lange brauche ich?", call(
        "calculate_travel_options", {"start": "home", "practice_ids": PRACTICES}))
    out = await appt.resume(out, "reject")
    assert appt.travel.calls == 0
    assert out["answer"] == t("confirm.rejected")
    assert not (out.get("appointment") or {}).get("travel_consent", {}).get("home")


async def test_start_location_question(appt):
    out = await appt.run("Wie lange brauche ich?",
                         call("calculate_travel_options", {"practice_ids": PRACTICES}),
                         AIMessage("Von wo?"))
    assert out["pending"] is None and appt.travel.calls == 0
    assert tt("ask.start_location", "de") in out["answer"]


async def test_slot_taken_offers_alternatives(appt):
    turn = appt.new_turn("P102", "conv-x")
    ctx = tool_context(turn, {"insured_person_id": "P102", "conversation_id": "conv-x"},
                       idempotency_key="other-person")
    taken = await appt.deps.tools.execute("book_appointment", {"slot_id": SLOT}, ctx)
    assert taken.status == "success"

    out = await appt.run("Bitte buchen", call("book_appointment", {"slot_id": SLOT}))
    out = await appt.resume(out, "approve",
                            call("search_appointments", {"practice_ids": ["PR-GP-01"]}),
                            AIMessage("Frei sind noch andere Termine."))
    assert out["answer"].startswith(tt("error.slot_taken", "de"))
    assert "Frei sind noch andere Termine." in out["answer"]
    assert [r["tool_name"] for r in out["tool_results"]][-1] == "search_appointments"
    assert out["awaiting_input"] is True and await appt.bookings() == 1


async def test_all_travel_down_aborts_step(appt_travel_down):
    env = appt_travel_down
    travel_call = call("calculate_travel_options", {"start": "home", "practice_ids": PRACTICES})
    out = await env.run("Wie lange brauche ich?", travel_call)
    out = await env.resume(out, "approve")  # no model call: the step is aborted
    assert out["answer"] == tt("error.travel_unavailable", "de")
    assert not re.search(r"\d", out["answer"])
    # with consent, the model's estimate after the failure is replaced as well
    out = await env.run("Nochmal bitte", travel_call, AIMessage("Etwa 20 Minuten."))
    assert out["answer"] == tt("error.travel_unavailable", "de")


async def test_english_input_english_confirmation(appt):
    out = await appt.run("I would like to book this appointment please",
                         call("book_appointment", {"slot_id": SLOT}), person="P103")
    assert out["language"] == "en"
    assert out["pending"]["summary"].startswith("Shall I book this appointment?")
    assert out["answer"].startswith(t("confirm.question", locale="en"))
    out = await appt.resume(out, "approve", AIMessage("Anything else?"), person="P103")
    assert "is booked" in out["answer"]


async def test_english_preference_for_unclear_input(appt):
    out = await appt.run("ok", AIMessage("Sure."), person="P103")
    assert out["language"] == "en"


async def test_german_line_from_p103_answers_german(appt):
    out = await appt.run("Ich brauche bitte einen Termin beim Hautarzt",
                         AIMessage("Gern, ich suche Praxen."), person="P103")
    assert out["language"] == "de" and out["last_clear_language"] == "de"
    prompt = str(appt.private_calls()[-1][0].content)
    assert "Answer in German" in prompt


async def test_audit_chain_reaches_customer_message(appt):
    out = await appt.run("Bitte buchen", call("book_appointment", {"slot_id": SLOT}))
    await appt.resume(out, "approve", AIMessage("Danke."))
    events = appt.events()
    by_id = {e.event_id: e for e in events}
    booked = appt.event("appointment.booked")
    assert set(booked.payload) == {"person_id", "booking_id", "practice_id", "slot_id"}
    chain, cur = [], booked
    while cur is not None:
        chain.append(cur.event_type)
        cur = by_id.get(cur.causation_id)
    assert chain[-1] == "customer.message.received"
    assert "action.confirmation.granted" in chain


async def test_fact_and_cancellation_have_own_confirmations(appt):
    out = await appt.run("Ich habe kein Auto mehr", call(
        "save_profile_fact", {"key": "has_car", "value": "false", "expected": None}))
    assert out["pending"]["data"]["confirmation"] == "fact"
    assert tt("fact.has_car.false", "de") in out["pending"]["summary"]
    out = await appt.resume(out, "approve", AIMessage("Notiert."))
    assert out["answer"].startswith(tt("done.fact_saved", "de",
                                       fact=tt("fact.has_car.false", "de")))

    out = await appt.run("Bitte buchen", call("book_appointment", {"slot_id": SLOT}))
    out = await appt.resume(out, "approve", AIMessage("Gebucht."))
    booking_id = next(r for r in out["tool_results"]
                      if r["tool_name"] == "book_appointment")["facts"]["booking_id"]
    out = await appt.run("Bitte absagen", call("cancel_appointment",
                                               {"booking_id": booking_id}))
    assert out["pending"]["data"]["confirmation"] == "cancellation"
    assert "absagen" in out["pending"]["summary"]
    out = await appt.resume(out, "approve", AIMessage("Abgesagt."))
    assert "ist abgesagt" in out["answer"]


async def test_switch_away_resets_appointment_state(appt):
    out = await appt.run("Wie lange brauche ich?", call(
        "calculate_travel_options", {"start": "home", "practice_ids": PRACTICES}))
    out = await appt.resume(out, "approve", AIMessage("17 min."))
    assert out["appointment"]["travel_consent"]["home"] is True
    out = await appt.run("Zeig mir lieber meine Leistungen", AIMessage("Welcher Zeitraum?"),
                         intent=Intent.BENEFIT_HISTORY)
    assert out["active_use_case"] == "benefit_history" and out["appointment"] == {}


async def test_new_conversation_asks_for_consent_again(appt):
    travel_call = call("calculate_travel_options", {"start": "home", "practice_ids": PRACTICES})
    out = await appt.run("Wie lange brauche ich?", travel_call)
    await appt.resume(out, "approve", AIMessage("17 min."))
    out = await appt.run("Wie lange brauche ich?", travel_call, conversation_id="conv-2")
    assert out["pending"]["data"]["confirmation"] == "external_transfer"


async def test_predicate_never_skips_side_effect_tools(agent_env):
    from langchain_core.messages import HumanMessage

    from agent_graphs.tool_agent import run_tool_agent
    from domain import UseCase

    agent_env.env.deps.travel = StubTravel()
    agent_env.script([call("book_appointment", {"slot_id": SLOT})])
    turn = agent_env.env.new_turn("P101", "conv-a")
    outcome = await run_tool_agent(
        turn=turn, use_case=UseCase.APPOINTMENT_BOOKING, system_prompt="test",
        messages=[HumanMessage("buchen")], insured_person_id="P101",
        conversation_id="conv-a", skip_confirmation=lambda name, args: True)
    assert outcome.pending is not None and outcome.pending.tool_name == "book_appointment"


def test_data_message_is_delimited_json():
    msg = data_message({"slots": [{"slot_id": "S1"}]}, {"tool": "x", "result": {"a": 1}})
    assert isinstance(msg, HumanMessage)
    content = str(msg.content)
    assert content.startswith("<facts>\n") and content.endswith("\n</facts>")
    payload = json.loads(content.removeprefix("<facts>\n").removesuffix("\n</facts>"))
    assert payload["earlier_results"]["slots"][0]["slot_id"] == "S1"
    assert payload["confirmed_action"]["tool"] == "x"
    assert data_message({}) is None


def test_record_is_compact():
    results = [{"tool_name": "search_appointments", "status": "success", "facts": {"slots": [
        {"slot_id": f"S{i}", "practice_id": "P", "start": "x"} for i in range(40)]}}]
    rec = update_record({}, results)
    assert len(rec["slots"]) == MAX_RECORD_SLOTS
    booked = {"tool_name": "book_appointment", "status": "success", "facts": {
        "booking_id": "B1", "practice_id": "P", "practice": "Praxis", "when": "w",
        "status": "booked"}}
    cancelled = {**booked, "tool_name": "cancel_appointment",
                 "facts": {**booked["facts"], "status": "cancelled"}}
    rec = update_record(rec, [booked, cancelled])
    assert rec["bookings"] == [{**booked["facts"], "status": "cancelled"}]


def test_prompt_has_security_rules():
    from agent_graphs.prompts import UNTRUSTED_DATA_RULES

    assert UNTRUSTED_DATA_RULES in with_rules(system_prompt("de"))


async def test_second_turn_books_with_id_from_stored_record(appt):
    out = await appt.run("Welche Termine hat PR-GP-01?",
                         call("search_appointments", {"practice_ids": ["PR-GP-01"]}),
                         AIMessage("Es gibt Termine am Montag, zum Beispiel um 9 Uhr."))
    slot_id = out["appointment"]["record"]["slots"][0]["slot_id"]
    assert slot_id not in out["answer"]  # only the record keeps the id

    out = await appt.run("Den ersten bitte", call("book_appointment", {"slot_id": slot_id}))
    sent = appt.private_calls()[-1]
    facts = [m for m in sent if isinstance(m, HumanMessage)
             and str(m.content).startswith("<facts>")]
    assert facts and slot_id in str(facts[-1].content)
    assert out["pending"]["tool_name"] == "book_appointment"
    assert out["pending"]["args"]["slot_id"] == slot_id

    out = await appt.resume(out, "approve", AIMessage("Gern."))
    booking = out["appointment"]["record"]["bookings"][-1]
    out = await appt.run("Bitte wieder absagen",
                         call("cancel_appointment", {"booking_id": booking["booking_id"]}))
    assert booking["booking_id"] in str([m.content for m in appt.private_calls()[-1]])
    assert out["pending"]["data"]["confirmation"] == "cancellation"


async def test_four_tool_rounds_fit_in_one_turn(appt):
    out = await appt.run(
        "Ich brauche einen Termin beim Hausarzt",
        call("get_profile_context", {}, "a"),
        call("search_practices", {"specialty": "Allgemeinmedizin"}, "b"),
        call("search_appointments", {"practice_ids": ["PR-GP-01"]}, "c"),
        call("book_appointment", {"slot_id": SLOT}, "d"))
    assert out["pending"]["tool_name"] == "book_appointment"


async def test_model_failure_after_confirmed_booking_keeps_outcome(appt):
    out = await appt.run("Bitte buchen", call("book_appointment", {"slot_id": SLOT}))
    out = await appt.resume(out, "approve", GatewayError("unavailable"))
    assert await appt.bookings() == 1
    assert "ist gebucht" in out["answer"]
    assert t("errors.model_unavailable") in out["answer"]
    assert any(r["tool_name"] == "book_appointment" for r in out["tool_results"])


async def test_model_failure_after_transfer_keeps_consent(appt):
    out = await appt.run("Wie lange brauche ich?", call(
        "calculate_travel_options", {"start": "home", "practice_ids": PRACTICES}))
    out = await appt.resume(out, "approve", GatewayError("unavailable"))
    assert out["appointment"]["travel_consent"]["home"] is True
    assert out["answer"] == t("errors.model_unavailable")
    assert out["appointment"]["record"]["travel"]["start"] == "home"


async def test_new_confirmation_after_saved_fact_keeps_outcome(appt):
    out = await appt.run("Ich habe kein Auto mehr, bitte buchen", call(
        "save_profile_fact", {"key": "has_car", "value": "false"}))
    out = await appt.resume(out, "approve", call("book_appointment", {"slot_id": SLOT}))
    saved = tt("done.fact_saved", "de", fact=tt("fact.has_car.false", "de"))
    assert out["pending"]["tool_name"] == "book_appointment"
    assert out["answer"].startswith(saved)
    assert t("confirm.question") in out["answer"]
