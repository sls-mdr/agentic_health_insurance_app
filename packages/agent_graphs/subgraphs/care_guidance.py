"""Care guidance (use case 6, Story 6 without step 11).

care_collect (clarify role and needs, max 3 questions) → care_rag_answer (RAG with the
reasoning model, rule-based next steps) → care_offer (offer a callback)."""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from agent_graphs.guard import guard_node
from agent_graphs.prompts import CARE_ANSWER_INSTRUCTIONS
from agent_graphs.prompts import CARE_COLLECT as PROMPTS_CARE_COLLECT
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from data_access import ProfileRepository
from domain import InsuredProfile, UseCase
from domain.care import CareSlots, NextStep, derive_next_steps, merge_slots, next_missing_slot
from domain.texts import t
from model_gateway.policy import POLICIES, role_for
from rag.citations import select_displayed_sources, validate_citations
from rag.graph import RagRequest, run_rag
from security.cloud_filter import filter_for_role, scrub_text
from tool_contracts import ToolResult

HISTORY_TURNS = 6

CARE_COLLECT_PROMPT = PROMPTS_CARE_COLLECT


async def load_profile(turn: TurnContext, person_id: str) -> InsuredProfile:
    async with turn.deps.session_factory() as session:
        profile = await ProfileRepository(session).get(person_id)
    if profile is None:
        raise LookupError(person_id)
    return profile


def scrubbed_history(state: MainState, profile: InsuredProfile) -> list[tuple[str, str]]:
    """Earlier turns (without the current message), names and numbers scrubbed."""
    msgs = [m for m in state.get("messages", [])[:-1]
            if isinstance(m, (HumanMessage, AIMessage))][-2 * HISTORY_TURNS:]
    return [("user" if isinstance(m, HumanMessage) else "assistant",
             scrub_text(str(m.content), profile)) for m in msgs]


class CareExtraction(BaseModel):
    slots: CareSlots


def flow_text(state: MainState, profile: InsuredProfile) -> str:
    """The person's messages of this conversation (last turns), scrubbed for cloud roles."""
    users = [m for m in state.get("messages", []) if isinstance(m, HumanMessage)]
    return "\n".join(f"- {scrub_text(str(m.content), profile)}"
                     for m in users[-HISTORY_TURNS:])


async def care_collect(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    profile = await load_profile(turn, state["insured_person_id"])
    care = dict(state.get("care") or {})
    old = CareSlots.model_validate(care.get("slots") or {})
    extraction = await turn.gateway.structured(
        role_for(UseCase.CARE_GUIDANCE, "care_collect"), CareExtraction,
        [SystemMessage(CARE_COLLECT_PROMPT),
         HumanMessage(f"Bisher bekannt: {old.model_dump_json(exclude_none=True)}\n"
                      f"Nachrichten:\n{flow_text(state, profile)}")],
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
    result = await run_rag(turn, RagRequest(
        question=scrub_text(situation_question(slots), profile), history=[],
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


async def care_offer(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    care = {**(state.get("care") or {}), "callback_offered": True}
    return {"answer": f"{state.get('answer') or ''}\n\n{t('care.offer_callback')}",
            "care": care, "awaiting_input": True}


def _after_answer(state: MainState) -> str:
    # a guarded failure clears tool_results; only offer a callback after a real answer
    return "offer" if state.get("tool_results") else "end"


def build_care_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("care_collect", guard_node(care_collect))
    g.add_node("care_rag_answer", guard_node(care_rag_answer))
    g.add_node("care_offer", care_offer)
    g.add_edge(START, "care_collect")
    g.add_conditional_edges("care_collect", _after_collect,
                            {"end": END, "answer": "care_rag_answer"})
    g.add_conditional_edges("care_rag_answer", _after_answer,
                            {"offer": "care_offer", "end": END})
    g.add_edge("care_offer", END)
    return g.compile()
