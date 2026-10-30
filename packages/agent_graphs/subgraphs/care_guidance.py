"""Care guidance (use case 6). M2: thin version — one RAG call over care_knowledge.
Replaced by the full care flow in M3."""

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from agent_graphs.guard import guard_node
from agent_graphs.nodes.begin_turn import last_user_text
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from data_access import ProfileRepository
from domain import InsuredProfile, UseCase
from rag.citations import select_displayed_sources, validate_citations
from rag.graph import RagRequest, run_rag
from security.cloud_filter import scrub_text

HISTORY_TURNS = 6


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
    g.add_node("care_rag", guard_node(care_rag))
    g.add_edge(START, "care_rag")
    g.add_edge("care_rag", END)
    return g.compile()
