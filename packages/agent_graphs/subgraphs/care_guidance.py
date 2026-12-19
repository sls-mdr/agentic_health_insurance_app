"""Care guidance (use case 6, Story 6 without step 11).

care_collect (clarify role and needs, max 3 questions) → care_rag_answer (RAG with the
reasoning model, rule-based next steps) → care_offer (offer a callback).
Once a callback was offered, the next turn goes to care_callback (confirmed callback).

Profile facts (spec 9): care_collect detects a fact in the person's last message with
`detect_fact` (regex, no model) and keeps the candidate in the care state only, never in a
cloud prompt. care_offer adds a separate paragraph when the value is new or changed. The
follow-up turn goes to care_fact (a confirmation for save_profile_fact) only when an offer
is open and the message holds an explicit "merken"/"speichern" phrase without a negation;
otherwise the callback path decides (so "Ja, bitte Rückruf" still books the callback)."""

import re
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from agent_graphs.guard import guard_node
from agent_graphs.nodes.begin_turn import last_user_text
from agent_graphs.prompts import CALLBACK_PROMPT, CARE_ANSWER_INSTRUCTIONS, wrap_user
from agent_graphs.prompts import CARE_COLLECT as PROMPTS_CARE_COLLECT
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from agent_graphs.subgraphs.appointment_booking import fact_text
from agent_graphs.tool_agent import PendingAction, run_tool_agent, tool_context
from agent_graphs.tools.appointments import build_appointment_service
from agent_graphs.tools.care import mask_phone
from appointments.store_sql import NONE_SENTINEL
from appointments.texts import tt
from data_access import ContactPointRepository, ProfileRepository
from domain import InsuredProfile, UseCase
from domain.care import CareSlots, NextStep, derive_next_steps, merge_slots, next_missing_slot
from domain.profile_facts import detect_fact
from domain.texts import t
from model_gateway.policy import POLICIES, role_for
from rag.citations import select_displayed_sources, validate_citations
from rag.graph import RagRequest, run_rag
from security.cloud_filter import filter_for_role, scrub_text
from tool_contracts import ToolResult

HISTORY_TURNS = 6
SAVE_PHRASE = re.compile(r"\b(merk\w*|speicher\w*)", re.IGNORECASE)
NEGATION = re.compile(r"\b(nicht|nein|kein\w*|nie)\b", re.IGNORECASE)

CARE_COLLECT_PROMPT = PROMPTS_CARE_COLLECT


async def load_profile(turn: TurnContext, person_id: str) -> InsuredProfile:
    async with turn.deps.session_factory() as session:
        profile = await ProfileRepository(session).get(person_id)
    if profile is None:
        raise LookupError(person_id)
    return profile


async def load_related(turn: TurnContext, person_id: str) -> list[InsuredProfile]:
    async with turn.deps.session_factory() as session:
        return await ProfileRepository(session).related_profiles(person_id)


class CareExtraction(BaseModel):
    slots: CareSlots


def flow_text(state: MainState, profile: InsuredProfile,
              related: list[InsuredProfile] | None = None) -> str:
    """The person's messages of this conversation (last turns), scrubbed for cloud roles.
    Only messages the care flow accepted: others (master data, blocked or unrouted ones) may
    hold personal data that scrubbing cannot know, such as a new address."""
    accepted = set(state.get("care_message_ids") or [])
    users = [m for m in state.get("messages", [])
             if isinstance(m, HumanMessage) and m.id in accepted]
    return "\n".join(f"- {wrap_user(scrub_text(str(m.content), profile, related or []))}"
                     for m in users[-HISTORY_TURNS:])


async def care_accept(state: MainState) -> dict:
    """Record the message routed to care. Its own step, so it also counts if care_collect
    fails."""
    last = next(m.id for m in reversed(state["messages"]) if isinstance(m, HumanMessage))
    ids = list(state.get("care_message_ids") or [])
    return {"care_message_ids": ids if last in ids else [*ids, last]}


async def care_collect(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    profile = await load_profile(turn, state["insured_person_id"])
    related = await load_related(turn, state["insured_person_id"])
    care = dict(state.get("care") or {})
    candidate = detect_fact(last_user_text(state))  # deterministic, state only
    if candidate:
        care["fact_candidate"] = {"key": candidate[0], "value": candidate[1]}
        care.pop("fact_offered", None)
    old = CareSlots.model_validate(care.get("slots") or {})
    extraction = await turn.gateway.structured(
        role_for(UseCase.CARE_GUIDANCE, "care_collect"), CareExtraction,
        [SystemMessage(CARE_COLLECT_PROMPT),
         HumanMessage(f"Bisher bekannt: {old.model_dump_json(exclude_none=True)}\n"
                      f"Nachrichten:\n{flow_text(state, profile, related)}")],
        purpose="care_collect", usage=turn.usage)
    slots = merge_slots(old, extraction.slots)
    asked = list(care.get("asked") or [])
    if slots.care_role and not care.get("role_clarified"):
        care["role_clarified"] = True
        await turn.emit("care.role.clarified", {"care_role": slots.care_role},
                        actor_type="agent", data_classification="personal")
    care["slots"] = slots.model_dump()
    missing = next_missing_slot(slots, asked)
    if missing is not None:
        care["asked"] = [*asked, missing]
        return {"active_use_case": UseCase.CARE_GUIDANCE.value, "care": care,
                "awaiting_input": True, "answer": t(f"care.ask.{missing}")}
    care["asked"] = asked
    await turn.emit("care.needs.collected",
                    {"filled": sorted(k for k, v in slots.model_dump().items() if v is not None)},
                    actor_type="agent", data_classification="personal")
    return {"active_use_case": UseCase.CARE_GUIDANCE.value, "care": care,
            "awaiting_input": False}


def _after_collect(state: MainState) -> str:
    return "end" if state.get("awaiting_input") or state.get("answer") else "answer"


def situation_question(slots: CareSlots) -> str:
    """A question built only from slot values (no names, numbers or addresses)."""
    who = {"self": "für mich selbst", "relative": "für eine angehörige Person",
           "other": "für eine andere Person"}.get(slots.care_role or "", "")
    parts = [f"Pflegesituation {who}".strip()]
    if slots.relation:
        parts.append(f"Beziehung: {slots.relation}")
    if slots.support_need:
        parts.append(f"Hilfebedarf: {slots.support_need}")
    if slots.has_care_level is not None:
        parts.append("Pflegegrad vorhanden" if slots.has_care_level else "noch kein Pflegegrad")
    if slots.living_situation:
        parts.append(f"Wohnsituation: {slots.living_situation}")
    if slots.acute_burden:
        parts.append(f"Belastung: {slots.acute_burden}")
    return "; ".join(parts) + ". Welche Unterstützung und Leistungen kommen in Frage?"


def render_steps(steps: list[NextStep]) -> str:
    lines = [f"{i}. **{s.title}**" + (f" ({s.legal_ref})" if s.legal_ref else "")
             + f": {s.detail}" for i, s in enumerate(steps, start=1)]
    return "### " + t("care.next_steps_heading") + "\n" + "\n".join(lines)


async def care_rag_answer(state: MainState, runtime: Runtime[TurnContext],
                          config: RunnableConfig) -> dict:
    turn = runtime.context
    profile = await load_profile(turn, state["insured_person_id"])
    slots = CareSlots.model_validate((state.get("care") or {}).get("slots") or {})
    steps = derive_next_steps(slots)
    role = role_for(UseCase.CARE_GUIDANCE, "rag_answer")
    facts = filter_for_role(
        role, {**slots.model_dump(), "region": profile.region,
               "next_steps": [s.model_dump() for s in steps]},
        POLICIES[UseCase.CARE_GUIDANCE].cloud_fields | {"next_steps"})
    related = await load_related(turn, state["insured_person_id"])
    result = await run_rag(turn, RagRequest(
        question=scrub_text(situation_question(slots), profile, related), history=[],
        collection="care_knowledge", use_case=UseCase.CARE_GUIDANCE, extra_facts=facts,
        answer_instructions=CARE_ANSWER_INSTRUCTIONS), config)
    await turn.emit("care.knowledge.retrieved",
                    {"status": result.status, "sources": len(result.sources)},
                    actor_type="agent", data_classification="internal")
    await turn.emit("care.next_steps.created", {"steps": [s.key for s in steps]},
                    actor_type="agent", data_classification="internal")
    if result.status == "insufficient":
        answer, sources = f"{t('rag.insufficient')}\n\n{render_steps(steps)}", []
    else:
        cited = validate_citations(result.answer, result.sources).cited
        answer = result.answer
        sources = select_displayed_sources(result.sources, cited)
    steps_result = ToolResult(tool_name="derive_next_steps", status="success", display="table",
                              facts={"steps": [s.model_dump() for s in steps]})
    return {"active_use_case": UseCase.CARE_GUIDANCE.value, "answer": answer,
            "sources": [s.model_dump() for s in sources],
            "rag_trace": result.trace.model_dump(),
            "tool_results": [steps_result.model_dump(mode="json")]}


async def current_facts(turn: TurnContext, state: MainState) -> tuple[dict, str | None]:
    """(stored facts, effective has_car as "true"/"false"): master data only counts for
    has_car when no fact exists, like in the appointment service."""
    service = build_appointment_service(tool_context(turn, state), emit_events=False)
    context = await service.profile_context(state["insured_person_id"])
    return context["facts"], "true" if context["has_car"] else "false"


async def care_offer(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    care = {**(state.get("care") or {}), "callback_offered": True}
    answer = f"{state.get('answer') or ''}\n\n{t('care.offer_callback')}"
    candidate = care.get("fact_candidate")
    care.pop("fact_offered", None)
    if candidate:
        key, value = candidate["key"], candidate["value"]
        try:
            facts, has_car = await current_facts(runtime.context, state)
        except LookupError:
            facts, has_car = {}, None
        effective = has_car if key == "has_car" else facts.get(key)
        text = fact_text(key, value, "de")
        if effective == value:  # known: nothing to offer, the callback offer stays alone
            care.pop("fact_candidate")
        else:
            answer += f"\n\n{t('profile.offer', fact=text)}"
            care["fact_offered"] = True
    return {"answer": answer, "care": care, "awaiting_input": True}


def _after_answer(state: MainState) -> str:
    # a guarded failure clears tool_results; only offer a callback after a real answer
    return "offer" if state.get("tool_results") else "end"


async def care_callback(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    """After the callback offer: a PRIVATE_DATA tool agent finds the contact point and
    proposes request_callback, which always waits for the person's confirmation."""
    turn = runtime.context
    outcome = await run_tool_agent(
        turn=turn, use_case=UseCase.CARE_GUIDANCE, system_prompt=CALLBACK_PROMPT,
        messages=state.get("messages", [])[-HISTORY_TURNS:],
        insured_person_id=state["insured_person_id"],
        conversation_id=state["conversation_id"])
    results = [r.model_dump(mode="json") for r in outcome.tool_results]
    if outcome.pending is not None:
        pending = await describe_callback(turn, state, outcome.pending)
        care = {k: v for k, v in (state.get("care") or {}).items() if k != "fact_offered"}
        return {"active_use_case": UseCase.CARE_GUIDANCE.value, "tool_results": results,
                "care": care, "pending": pending.model_dump()}
    # answered without a callback (e.g. "nein danke" or a follow-up question): flow ends
    return {"active_use_case": UseCase.CARE_GUIDANCE.value, "tool_results": results,
            "answer": outcome.answer or t("errors.tool_failed"), "care": {},
            "awaiting_input": False}


async def care_fact(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    """"Ja, bitte merken": a confirmation for save_profile_fact, built without a model.
    Nothing is saved before the person approves."""
    turn = runtime.context
    care = dict(state.get("care") or {})
    candidate = care.pop("fact_candidate")
    care.pop("fact_offered", None)
    # a correction in the same message ("doch ein Auto, merken") replaces the offered value
    corrected = detect_fact(last_user_text(state))
    key, value = corrected or (candidate["key"], candidate["value"])
    facts, has_car = await current_facts(turn, state)
    if (has_car if key == "has_car" else facts.get(key)) == value:
        return {"active_use_case": UseCase.CARE_GUIDANCE.value, "care": care,
                "answer": t("profile.known", fact=fact_text(key, value, "de")),
                "awaiting_input": False}
    # expected guards against a concurrent change of the stored fact (not master data)
    expected = facts.get(key, NONE_SENTINEL)
    text = fact_text(key, value, "de")
    pending = PendingAction(
        confirmation_id=uuid4().hex, kind="action", tool_name="save_profile_fact",
        args={"key": key, "value": value, "expected": expected},
        summary=tt("confirm.fact", "de", fact=text),
        data={"confirmation": "fact", "fact": text, "lang": "de"})
    return {"active_use_case": UseCase.CARE_GUIDANCE.value, "care": care,
            "pending": pending.model_dump()}


async def describe_callback(turn: TurnContext, state: MainState,
                            pending: PendingAction) -> PendingAction:
    """Human-readable confirmation: purpose, contact point, topic, time, masked phone."""
    async with turn.deps.session_factory() as session:
        point = await ContactPointRepository(session).get(
            str(pending.args.get("contact_point_id", "")))
        profile = await ProfileRepository(session).get(state["insured_person_id"])
    times = {"morning": "vormittags", "afternoon": "nachmittags", "any": "egal"}
    data = {"contact_point": point.name if point else pending.args.get("contact_point_id"),
            "topic": pending.args.get("topic", ""),
            "preferred_time": times.get(pending.args.get("preferred_time", "any"), "egal"),
            "phone": mask_phone(profile.phone) if profile else ""}
    name = point.name if point else ""
    return pending.model_copy(update={"summary": t("care.callback_summary", name=name),
                                      "data": data})


def wants_fact_saved(state: MainState) -> bool:
    """Both offers can be open. An explicit save phrase picks the fact, anything else
    (including "Ja, bitte") goes the callback path."""
    care = state.get("care") or {}
    if not (care.get("fact_offered") and care.get("fact_candidate")):
        return False
    text = last_user_text(state)
    return bool(SAVE_PHRASE.search(text)) and not NEGATION.search(text)


def _entry(state: MainState) -> str:
    if wants_fact_saved(state):
        return "fact"
    return "callback" if (state.get("care") or {}).get("callback_offered") else "collect"


def build_care_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("care_accept", care_accept)
    g.add_node("care_collect", guard_node(care_collect))
    g.add_node("care_rag_answer", guard_node(care_rag_answer))
    g.add_node("care_offer", care_offer)
    g.add_node("care_callback", guard_node(care_callback))
    g.add_node("care_fact", guard_node(care_fact))
    g.add_conditional_edges(START, _entry, {"callback": "care_callback", "fact": "care_fact",
                                            "collect": "care_accept"})
    g.add_edge("care_fact", END)
    g.add_edge("care_accept", "care_collect")
    g.add_edge("care_callback", END)
    g.add_conditional_edges("care_collect", _after_collect,
                            {"end": END, "answer": "care_rag_answer"})
    g.add_conditional_edges("care_rag_answer", _after_answer,
                            {"offer": "care_offer", "end": END})
    g.add_edge("care_offer", END)
    return g.compile()
