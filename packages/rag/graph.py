"""RAG subgraph with query translation (Spec 5.7).

contextualize → translate_query → retrieve → fuse_and_dedupe → grade_context
→ answer_with_citations | insufficient
The model role of every step comes from the calling use case's ModelPolicy (design 6.11).
"""

import asyncio
import json
from typing import Any, Literal, TypedDict

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field

from agent_graphs.prompts import wrap_user
from agent_graphs.runtime import TurnContext
from domain import UseCase
from domain.texts import t
from model_gateway import ModelRole
from model_gateway.policy import PolicyViolation, role_for
from rag import prompts
from rag.citations import validate_citations
from rag.fusion import reciprocal_rank_fusion
from rag.models import Hit, HitView, RagTrace, Source
from security.cloud_filter import FORBIDDEN_KEYS

logger = structlog.get_logger(__name__)


class RagRequest(BaseModel):
    question: str
    history: list[tuple[str, str]]
    collection: Literal["legal_knowledge", "care_knowledge"]
    use_case: UseCase
    extra_facts: dict = {}
    answer_instructions: str = ""
    use_translation: bool = True
    k_per_query: int = 5
    final_k: int = 6


class RagResult(BaseModel):
    status: Literal["answered", "insufficient"]
    answer: str
    sources: list[Source]
    trace: RagTrace
    contexts: list[str] = []  # full texts of the fused hits (used by the RAGAs evaluation)


class StandaloneQuestion(BaseModel):
    question: str


class QueryVariants(BaseModel):
    variants: list[str] = Field(min_length=3, max_length=3)
    step_back: str | None = None


class ContextGrade(BaseModel):
    sufficient: bool
    reason: str


class RagState(TypedDict, total=False):
    req: dict
    standalone: str
    variants: list[str]
    step_back: str | None
    hits_per_query: dict[str, list[dict]]
    fused: list[dict]
    sources: list[dict]
    grade_sufficient: bool
    grade_reason: str
    answer: str
    status: str


def _req(state: RagState) -> RagRequest:
    return RagRequest.model_validate(state["req"])


def _write(step: str, detail: dict) -> None:
    try:
        get_stream_writer()({"rag_step": step, "detail": detail})
    except RuntimeError:  # not running inside a streaming graph context
        pass


async def contextualize(state: RagState, runtime: Runtime[TurnContext]) -> dict:
    turn, req = runtime.context, _req(state)
    if not req.history:
        standalone = req.question
    else:
        history = "\n".join(f"{role}: {text}" for role, text in req.history)
        out = await turn.gateway.structured(
            role_for(req.use_case, "rag_contextualize"), StandaloneQuestion,
            [SystemMessage(prompts.CONTEXTUALIZE),
             HumanMessage(f"Verlauf:\n{wrap_user(history)}\n\n"
                          f"Letzte Frage: {wrap_user(req.question)}")],
            purpose="rag_contextualize", usage=turn.usage)
        standalone = out.question
    await turn.emit("rag.query.rewritten",
                    {"rewritten": bool(req.history), "original_chars": len(req.question),
                     "standalone_chars": len(standalone)},
                    actor_type="agent", data_classification="personal")
    _write("contextualize", {"standalone_question": standalone})
    return {"standalone": standalone}


async def translate_query(state: RagState, runtime: Runtime[TurnContext]) -> dict:
    turn, req = runtime.context, _req(state)
    if not req.use_translation:
        variants, step_back = [state["standalone"]], None
    else:
        legal = req.collection == "legal_knowledge"
        out = await turn.gateway.structured(
            role_for(req.use_case, "rag_translate"), QueryVariants,
            [SystemMessage(prompts.TRANSLATE.format(
                step_back_rule=prompts.STEP_BACK_LEGAL if legal else prompts.NO_STEP_BACK)),
             HumanMessage(wrap_user(state["standalone"]))],
            purpose="rag_translate", usage=turn.usage)
        variants, step_back = out.variants, (out.step_back if legal else None)
    _write("translate_query", {"variants": variants, "step_back": step_back})
    return {"variants": variants, "step_back": step_back}


def _queries(state: RagState) -> list[str]:
    queries = [state["standalone"]]
    if _req(state).use_translation:
        queries += state["variants"]
    if state.get("step_back"):
        queries.append(state["step_back"])
    return list(dict.fromkeys(queries))  # keep order, drop duplicates


KEYWORD_SUFFIX = " · Stichwortsuche"


async def retrieve(state: RagState, runtime: Runtime[TurnContext]) -> dict:
    """Vector search per query; with hybrid search also a BM25 keyword list per query.
    Every list goes into Reciprocal Rank Fusion as its own ranking."""
    turn, req = runtime.context, _req(state)
    store = turn.deps.store
    if store is None:
        raise RuntimeError("knowledge store not configured")
    hybrid = turn.deps.settings.rag_hybrid and hasattr(store, "hybrid_query")
    where = {"lang": "de"}

    async def search(q: str) -> tuple[list, list]:
        if hybrid:
            return await store.hybrid_query(req.collection, q, req.k_per_query, where=where)
        return await store.query(req.collection, q, req.k_per_query, where=where), []

    queries = _queries(state)
    # The queries are independent: run them concurrently. Each one is an embedding call
    # (network round trip to OpenRouter) plus a Chroma lookup, so the step now takes about
    # as long as the slowest query instead of the sum of all. gather keeps the order.
    results = await asyncio.gather(*(search(q) for q in queries))
    per_query: dict[str, list[dict]] = {}
    keyword_lists = 0
    for q, (vector_hits, keyword_hits) in zip(queries, results):
        per_query[q] = [h.model_dump() for h in vector_hits]
        if keyword_hits:
            per_query[q + KEYWORD_SUFFIX] = [h.model_dump() for h in keyword_hits]
            keyword_lists += 1
    all_hits = [h for hits in per_query.values() for h in hits]
    top = max((h["score"] for h in all_hits), default=0.0)
    await turn.emit("rag.retrieval.completed",
                    {"collection": req.collection, "queries": len(per_query) - keyword_lists,
                     "keyword_lists": keyword_lists, "hits": len(all_hits),
                     "top_score": round(top, 4)},
                    actor_type="agent", data_classification="internal")
    _write("retrieve", {"hits_per_query": {
        q: [{"title": h["metadata"]["title"], "section": h["metadata"]["section"],
             "score": round(h["score"], 3)} for h in hits] for q, hits in per_query.items()}})
    return {"hits_per_query": per_query}


async def fuse_and_dedupe(state: RagState, runtime: Runtime[TurnContext]) -> dict:
    req = _req(state)
    ranked = [[Hit.model_validate(h) for h in hits]
              for hits in state["hits_per_query"].values()]
    fused = reciprocal_rank_fusion(ranked, top_n=req.final_k)
    sources = [Source(number=i, title=h.metadata.title, url=h.metadata.url,
                      excerpt=h.text[:300], score=h.score, as_of=h.metadata.as_of,
                      collection=h.metadata.collection, section=h.metadata.section)
               for i, h in enumerate(fused, start=1)]
    _write("fuse_and_dedupe", {"fused": [s.title for s in sources]})
    return {"fused": [h.model_dump() for h in fused],
            "sources": [s.model_dump() for s in sources]}


def _source_blocks(state: RagState) -> str:
    fused = [Hit.model_validate(h) for h in state["fused"]]
    return "\n".join(
        f'<source n="{i}" title="{h.metadata.title}" section="{h.metadata.section}">\n'
        f"{h.text}\n</source>" for i, h in enumerate(fused, start=1))


async def grade_context(state: RagState, runtime: Runtime[TurnContext]) -> dict:
    turn, req = runtime.context, _req(state)
    min_score = turn.deps.settings.rag_min_score
    if not any(h["score"] >= min_score for h in state["fused"]):
        sufficient, reason = False, f"no hit with score >= {min_score}"
    else:
        grade = await turn.gateway.structured(
            role_for(req.use_case, "rag_grade"), ContextGrade,
            [SystemMessage(prompts.GRADE),
             HumanMessage(f"Frage: {wrap_user(state['standalone'])}\n\n"
                          f"{_source_blocks(state)}")],
            purpose="rag_grade", usage=turn.usage)
        sufficient, reason = grade.sufficient, grade.reason
    await turn.emit("rag.context.graded", {"sufficient": sufficient},
                    actor_type="agent", data_classification="internal")
    _write("grade_context", {"sufficient": sufficient, "reason": reason})
    return {"grade_sufficient": sufficient, "grade_reason": reason}


async def answer_with_citations(state: RagState, runtime: Runtime[TurnContext]) -> dict:
    turn, req = runtime.context, _req(state)
    role = role_for(req.use_case, "rag_answer")
    facts = json.dumps(req.extra_facts, ensure_ascii=False, default=str)
    msg = await turn.gateway.complete(role, [
        SystemMessage(prompts.ANSWER.format(instructions=req.answer_instructions)),
        HumanMessage(f"{_source_blocks(state)}\n\n<facts>\n{facts}\n</facts>\n\n"
                     f"Frage: {wrap_user(state['standalone'])}")],
        purpose="rag_answer", usage=turn.usage)
    sources = [Source.model_validate(s) for s in state["sources"]]
    check = validate_citations(str(msg.content), sources)
    if check.removed:
        logger.warning("citation_removed", removed=check.removed)
    await turn.emit("rag.answer.created", {"cited": check.cited, "removed": check.removed},
                    actor_type="agent", data_classification="internal",
                    model_route=role.value)
    _write("answer_with_citations", {"cited": check.cited})
    return {"answer": check.answer, "status": "answered"}


async def insufficient(state: RagState, runtime: Runtime[TurnContext]) -> dict:
    return {"answer": t("rag.insufficient"), "status": "insufficient", "sources": []}


def _after_grade(state: RagState) -> str:
    return "answer_with_citations" if state.get("grade_sufficient") else "insufficient"


def _build():
    g = StateGraph(RagState, context_schema=TurnContext)
    for name, fn in [("contextualize", contextualize), ("translate_query", translate_query),
                     ("retrieve", retrieve), ("fuse_and_dedupe", fuse_and_dedupe),
                     ("grade_context", grade_context),
                     ("answer_with_citations", answer_with_citations),
                     ("insufficient", insufficient)]:
        g.add_node(name, fn)
    g.add_edge(START, "contextualize")
    g.add_edge("contextualize", "translate_query")
    g.add_edge("translate_query", "retrieve")
    g.add_edge("retrieve", "fuse_and_dedupe")
    g.add_edge("fuse_and_dedupe", "grade_context")
    g.add_conditional_edges("grade_context", _after_grade)
    g.add_edge("answer_with_citations", END)
    g.add_edge("insufficient", END)
    return g.compile(checkpointer=False)  # never persisted, never interrupted


RAG_GRAPH = _build()


def _hit_views(hits: list[dict], numbers: dict[str, int]) -> list[HitView]:
    return [HitView(number=numbers.get(h["chunk_id"]), title=h["metadata"]["title"],
                    section=h["metadata"]["section"], score=h["score"]) for h in hits]


async def run_rag(turn: TurnContext, req: RagRequest,
                  config: RunnableConfig | None = None) -> RagResult:
    if role_for(req.use_case, "rag_answer") != ModelRole.PRIVATE_DATA:
        leaked = FORBIDDEN_KEYS & set(req.extra_facts)
        if leaked:
            raise PolicyViolation(f"identifying fields for a cloud role: {sorted(leaked)}")
    out: dict[str, Any] = await RAG_GRAPH.ainvoke({"req": req.model_dump()}, config=config,
                                                  context=turn)
    numbers = {h["chunk_id"]: i for i, h in enumerate(out.get("fused", []), start=1)}
    trace = RagTrace(
        original_question=req.question, standalone_question=out["standalone"],
        variants=out["variants"], step_back=out.get("step_back"),
        hits_per_query={q: _hit_views(h, numbers) for q, h in out["hits_per_query"].items()},
        fused=_hit_views(out.get("fused", []), numbers),
        grade_sufficient=bool(out.get("grade_sufficient")),
        grade_reason=out.get("grade_reason", ""))
    return RagResult(status=out["status"], answer=out["answer"],
                     sources=[Source.model_validate(s) for s in out.get("sources", [])],
                     trace=trace, contexts=[h["text"] for h in out.get("fused", [])])
