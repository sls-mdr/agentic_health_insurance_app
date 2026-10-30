"""Care guidance (use case 6, Story 6 without step 11).

care_collect (clarify role and needs, max 3 questions) → care_rag (answer)."""

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from agent_graphs.guard import guard_node
from agent_graphs.nodes.begin_turn import last_user_text
from agent_graphs.prompts import CARE_COLLECT as PROMPTS_CARE_COLLECT
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from data_access import ProfileRepository
from domain import InsuredProfile, UseCase
from domain.care import CareSlots, merge_slots, next_missing_slot
from domain.texts import t
from model_gateway.policy import role_for
from rag.citations import select_displayed_sources, validate_citations
from rag.graph import RagRequest, run_rag
from security.cloud_filter import scrub_text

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


async def care_rag(state: MainState, runtime: Runtime[TurnContext],
                   config: RunnableConfig) -> dict:
    turn = runtime.context
    profile = await load_profile(turn, state["insured_person_id"])
    result = await run_rag(turn, RagRequest(
        question=scrub_text(last_user_text(state), profile),
        history=scrubbed_history(state, profile),
        collection="care_knowledge", use_case=UseCase.CARE_GUIDANCE), config)
    cited = validate_citations(result.answer, result.sources).cited
    return {"active_use_case": UseCase.CARE_GUIDANCE.value, "answer": result.answer,
            "sources": [s.model_dump() for s in select_displayed_sources(result.sources, cited)],
            "rag_trace": result.trace.model_dump()}


def build_care_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("care_collect", guard_node(care_collect))
    g.add_node("care_rag", guard_node(care_rag))
    g.add_edge(START, "care_collect")
    g.add_conditional_edges("care_collect", _after_collect, {"end": END, "answer": "care_rag"})
    g.add_edge("care_rag", END)
    return g.compile()
