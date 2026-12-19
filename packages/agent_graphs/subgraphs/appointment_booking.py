"""Appointment booking (Story 3): function calling with four separate confirmations.

The model drives the flow with the seven appointment tools. The gates sit here, not in the
prompt: fact, external transfer, booking and cancellation become a PendingAction with a
fixed summary from appointments/locales. After a confirmed action, execute_confirmed
returns here (pending.data["return_to"]) and the agent answers with the result.

Travel consent holds per conversation and start location (state["appointment"]).
"""

import json
from collections.abc import Callable
from datetime import datetime
from typing import Any

from langchain_core.messages import HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import ValidationError

from agent_graphs.guard import guard_node
from agent_graphs.nodes.begin_turn import last_user_text
from agent_graphs.prompts import with_rules
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from agent_graphs.tool_agent import PendingAction, run_tool_agent, tool_context
from agent_graphs.tools.appointments import build_appointment_service
from appointments.language import choose_language
from appointments.models import AppointmentError, Lang
from appointments.prompts import system_prompt
from appointments.service import AppointmentService
from appointments.slots import TZ
from appointments.store_sql import SqlAppointmentStore
from appointments.texts import keys, tt
from appointments.tools import TOOL_BY_NAME, BookAppointmentArgs, CalculateTravelArgs
from domain import UseCase
from domain.texts import t
from model_gateway import GatewayError

HISTORY_WINDOW = 8
MAX_ROUNDS = 5  # profile → practices → slots → book fits in one turn
MAX_RECORD_PRACTICES = 5
MAX_RECORD_SLOTS = 15
MAX_RECORD_BOOKINGS = 5
COMPLETED_INSTRUCTION = (
    "The action the user just confirmed has already been executed; its result is under "
    "confirmed_action in <facts>. Do not call that tool again for it. Report the outcome "
    "briefly and continue with the next step, if any."
)
TRAVEL_TOOL = "calculate_travel_options"
TRAVEL_SERVICES = "Transitous, OSRM"
RETURN_TO = "appointment_booking"


# --- texts -------------------------------------------------------------------------------

def format_when(value: datetime | str, lang: Lang) -> str:
    """Slot time in Europe/Berlin, as in the booking summary."""
    when = datetime.fromisoformat(value) if isinstance(value, str) else value
    local = when.astimezone(TZ)
    return f"{local:%d.%m.%Y, %H:%M} Uhr" if lang == "de" else f"{local:%a %d %b %Y, %H:%M}"


def fact_text(key: str, value: str | None, lang: Lang) -> str:
    """Readable fact, e.g. 'Sie haben kein Auto'; falls back to 'key: value'."""
    norm = str(value).strip().lower() if value is not None else None
    for candidate in (f"fact.{key}.{norm}", f"fact.{key}"):
        if candidate in keys(lang):
            return tt(candidate, lang, value=value)
    return key if value is None else f"{key}: {value}"


def _fact_done(facts: dict, lang: Lang) -> str:
    done = "done.fact_revoked" if facts.get("status") == "revoked" else "done.fact_saved"
    return tt(done, lang, fact=fact_text(facts.get("key", ""), facts.get("value"), lang))


# success texts of the confirmed appointment tools (used by confirmation.result_text)
APPOINTMENT_SUCCESS_TEXT: dict[str, Callable[[dict, Any], str]] = {
    "book_appointment": lambda facts, lang: tt(
        "done.booked", lang, practice=facts["practice"], when=format_when(facts["when"], lang)),
    "cancel_appointment": lambda facts, lang: tt(
        "done.cancelled", lang, practice=facts["practice"],
        when=format_when(facts["when"], lang)),
    "save_profile_fact": _fact_done,
}


def data_message(record: dict, confirmed: dict | None = None) -> HumanMessage | None:
    """Earlier results (and the confirmed action's result) as delimited data.

    A <facts> block in a non-system message: the security rules treat it as data, never
    as instructions (it can hold person-derived text such as fact values)."""
    payload: dict = {}
    if record:
        payload["earlier_results"] = record
    if confirmed is not None:
        payload["confirmed_action"] = confirmed
    if not payload:
        return None
    body = json.dumps(payload, ensure_ascii=False, default=str)
    return HumanMessage(f"<facts>\n{body}\n</facts>")


# --- result record (kept across turns; the chat history holds only answers) ------------

def _travel_summary(facts: dict) -> dict:
    return {"start": facts.get("start"), "options": [
        {"practice_id": o.get("practice_id"),
         "minutes": {leg.get("mode"): leg.get("duration_min") for leg in o.get("legs", [])
                     if leg.get("status") == "ok"}}
        for o in (facts.get("options") or [])[:MAX_RECORD_PRACTICES]]}


def update_record(record: dict, results: list[dict]) -> dict:
    """Compact IDs of the latest practices, slots, bookings and travel times."""
    rec = {k: (list(v) if isinstance(v, list) else v) for k, v in (record or {}).items()}
    for r in results:
        if r.get("status") != "success":
            continue
        name, facts = r.get("tool_name"), r.get("facts") or {}
        if name == "search_practices" and "practices" in facts:
            rec["practices"] = [{"practice_id": p["id"], "name": p["name"],
                                 "district": p.get("district")}
                                for p in facts["practices"][:MAX_RECORD_PRACTICES]]
        elif name == "search_appointments":
            rec["slots"] = [{"slot_id": x["slot_id"], "practice_id": x["practice_id"],
                             "start": x["start"]}
                            for x in (facts.get("slots") or [])[:MAX_RECORD_SLOTS]]
        elif name == TRAVEL_TOOL and "options" in facts:
            rec["travel"] = _travel_summary(facts)
        elif name in ("book_appointment", "cancel_appointment") and "booking_id" in facts:
            entry = {k: facts.get(k) for k in ("booking_id", "practice_id", "practice",
                                               "when", "status")}
            others = [b for b in rec.get("bookings", [])
                      if b["booking_id"] != entry["booking_id"]]
            rec["bookings"] = [*others, entry][-MAX_RECORD_BOOKINGS:]
    return rec


# --- consent -----------------------------------------------------------------------------

def consent_predicate(consent: dict[str, bool], starts: list[str]
                      ) -> Callable[[str, dict], bool]:
    """Skip the transfer confirmation only when no data leaves without consent.

    The start is resolved like the service does: args["start"], else the only valid
    start. With no resolvable start the tool returns needs=start_location or
    location_unknown before any external call, so there is nothing to confirm.
    """

    def skip(name: str, args: dict) -> bool:
        if name != TRAVEL_TOOL:
            return False
        start = args.get("start")
        if start is None:
            if len(starts) != 1:
                return True
            start = starts[0]
        if start not in starts:
            return True  # location_unknown: no external call
        return bool(consent.get(start))

    return skip


def _appointment_state(state: MainState) -> dict:
    old = state.get("appointment") or {}
    consent = {"home": False, "work": False, **(old.get("travel_consent") or {})}
    return {**old, "travel_consent": consent}


# --- confirmation summaries ----------------------------------------------------------------

async def _summarise(pending: PendingAction, *, state: MainState, service: AppointmentService,
                     store: SqlAppointmentStore, profile: dict, lang: Lang
                     ) -> PendingAction | None:
    """Fixed summary per confirmation; None when the action cannot be described (the
    call is invalid, e.g. an unknown slot or booking)."""
    name, args = pending.tool_name or "", pending.args
    person = state["insured_person_id"]
    data: dict = {"return_to": RETURN_TO, "lang": lang,
                  "confirmation": TOOL_BY_NAME[name].confirmation}
    try:
        if name == "book_appointment":
            summary = await service.booking_summary(
                person, BookAppointmentArgs.model_validate(args), lang)
        elif name == TRAVEL_TOOL:
            parsed = CalculateTravelArgs.model_validate(args)
            start = parsed.start or profile["starts"][0]  # resolved by consent_predicate
            loc = next(s for s in await store.start_locations(person) if s.kind == start)
            shared = tt("label.shared_transfer", lang, start=tt(f"label.start.{start}", lang),
                        lat=f"{loc.location.lat:.3f}", lon=f"{loc.location.lon:.3f}",
                        count=len(dict.fromkeys(parsed.practice_ids)),
                        services=TRAVEL_SERVICES)
            summary = tt("confirm.external_transfer", lang, shared=shared)
            data["start"] = start
        elif name == "cancel_appointment":
            booking = next(b for b in await store.bookings(person)
                           if b.id == args.get("booking_id"))
            practice = await store.practice(booking.practice_id)
            summary = tt("confirm.cancellation", lang,
                         practice=practice.name if practice else booking.practice_id,
                         when=format_when(booking.start, lang))
        else:  # save_profile_fact
            key, value = str(args.get("key", "")), args.get("value")
            if value is None:
                data["fact"] = fact_text(key, profile["facts"].get(key), lang)
                summary = tt("confirm.fact_revoke", lang, fact=data["fact"])
            else:
                data["fact"] = fact_text(key, str(value), lang)
                summary = tt("confirm.fact", lang, fact=data["fact"])
    except (AppointmentError, ValidationError, StopIteration, IndexError):
        return None
    return pending.model_copy(update={"summary": summary, "data": data})


def _fixed_text(tool: str | None, result: dict, data: dict, lang: Lang,
                executed_answer: str | None) -> str | None:
    """Checked text for the confirmed action's outcome; the agent adds the rest."""
    if tool == TRAVEL_TOOL:
        return None  # the agent presents the travel times
    if result.get("error_code") == "slot_taken":
        return tt("error.slot_taken", lang)
    if tool == "save_profile_fact" and result.get("status") == "success" and data.get("fact"):
        revoked = result.get("facts", {}).get("status") == "revoked"
        return tt("done.fact_revoked" if revoked else "done.fact_saved", lang, fact=data["fact"])
    return executed_answer


def _travel(results: list[dict]) -> list[dict]:
    return [r for r in results if r.get("tool_name") == TRAVEL_TOOL]


def _join(*parts: str | None) -> str:
    return "\n\n".join(p for p in parts if p)


# --- node --------------------------------------------------------------------------------

async def appointment_agent(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    person = state["insured_person_id"]
    # the graph's own lookups emit no events; only tool calls are audited
    service = build_appointment_service(tool_context(turn, state), emit_events=False)
    store = SqlAppointmentStore(turn.deps.session_factory)
    try:
        profile = await service.profile_context(person)
    except LookupError:
        profile = {"starts": [], "facts": {}}
    lang, last_clear = choose_language(last_user_text(state), state.get("last_clear_language"),
                                       profile["facts"].get("preferred_language"))
    appointment = _appointment_state(state)
    consent = appointment["travel_consent"]
    results = list(state.get("tool_results") or [])
    record = appointment.get("record") or {}
    out: dict = {"active_use_case": UseCase.APPOINTMENT_BOOKING.value, "language": lang,
                 "last_clear_language": last_clear, "appointment": appointment,
                 "decision": None, "awaiting_input": True}

    prefix: str | None = None
    confirmed: dict | None = None
    prompt = with_rules(system_prompt(lang))
    decision = state.get("decision") or {}
    returned = decision.get("return_to") == RETURN_TO
    if returned:
        # back from execute_confirmed: its result is the last entry of tool_results
        tool, data = decision.get("tool_name"), decision.get("data") or {}
        result = results[-1] if results else {}
        if tool == TRAVEL_TOOL and data.get("start"):
            consent[data["start"]] = True
        if result.get("error_code") == "travel_unavailable":
            # every travel service failed: abort the step, never an estimate
            return {**out, "tool_results": results,
                    "answer": tt("error.travel_unavailable", lang)}
        if tool == "book_appointment" and result.get("status") == "success":
            out["awaiting_input"] = False
        prefix = _fixed_text(tool, result, data, lang, state.get("answer"))
        record = update_record(record, results)
        appointment["record"] = record
        confirmed = {"tool": tool, "status": result.get("status"),
                     "error_code": result.get("error_code"), "result": result.get("facts")}
        prompt = f"{prompt}\n\n{COMPLETED_INSTRUCTION}"

    message = data_message(record, confirmed)
    try:
        outcome = await run_tool_agent(
            turn=turn, use_case=UseCase.APPOINTMENT_BOOKING, system_prompt=prompt,
            messages=state.get("messages", [])[-HISTORY_WINDOW:], insured_person_id=person,
            conversation_id=state["conversation_id"], max_rounds=MAX_ROUNDS,
            skip_confirmation=consent_predicate(consent, profile["starts"]),
            context=[message] if message else None)
    except GatewayError:
        if not returned:
            raise  # guard_node answers; nothing was executed in this turn
        # the confirmed action is committed: say so, keep consent and results
        return {**out, "tool_results": results,
                "answer": _join(prefix, t("errors.model_unavailable", locale=lang))}
    new = [r.model_dump(mode="json") for r in outcome.tool_results]
    out["tool_results"] = results + new
    appointment["record"] = update_record(record, new)

    travel = _travel(new)
    if any(r.get("error_code") == "travel_unavailable" for r in travel):
        return {**out, "answer": tt("error.travel_unavailable", lang)}
    if any(r.get("facts", {}).get("needs") == "start_location" for r in travel):
        return {**out, "answer": _join(prefix, tt("ask.start_location", lang))}
    if outcome.pending is not None:
        pending = await _summarise(outcome.pending, state=state, service=service, store=store,
                                   profile=profile, lang=lang)
        if pending is not None:
            if prefix:  # keep the confirmed action's outcome visible above the question
                pending.data["preface"] = prefix
            return {**out, "pending": pending.model_dump()}
        return {**out, "answer": _join(prefix, t("errors.tool_failed", locale=lang))}
    if outcome.aborted:
        return {**out, "answer": _join(prefix, t("errors.tool_failed", locale=lang))}
    return {**out, "answer": _join(prefix, outcome.answer) or t("errors.tool_failed",
                                                                 locale=lang)}


def build_appointment_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("appointment_agent", guard_node(appointment_agent))
    g.add_edge(START, "appointment_agent")
    g.add_edge("appointment_agent", END)
    return g.compile()
