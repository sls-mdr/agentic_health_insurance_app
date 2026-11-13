"""Notice explanation and objection (use case 5, Story 5). PRIVATE_DATA only.

Stages: none → awaiting_review → explained → collecting_reasons → draft_pending → saved.
The data review and the save confirmation run through the main graph's confirmation
nodes; they return here via `notice_after_review` and `notice_after_save`.
"""

import re
from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from agent_graphs.guard import guard_node
from agent_graphs.prompts import NOTICE_EXPLAIN_INSTRUCTIONS, REASONS_PROMPT, wrap_user
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from agent_graphs.tool_agent import PendingAction, tool_context
from data_access import ProfileRepository
from domain import UseCase
from domain.deadlines import DeadlineResult
from domain.notice import (
    NoticeContent,
    apply_corrections,
    render_objection_draft,
    review_fields,
)
from domain.texts import t
from model_gateway.policy import role_for
from rag.citations import select_displayed_sources, validate_citations
from rag.graph import RagRequest, run_rag
from rag.models import Source

_TOOL_ERROR_TEXT = {"not_found": "notice.not_found", "unreadable": "notice.unreadable"}


def _notice(state: MainState) -> dict:
    return dict(state.get("notice") or {})


async def notice_start(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    notice = _notice(state)
    document_id = state.get("document_id") or notice.get("document_id")
    base = {"active_use_case": UseCase.NOTICE_OBJECTION.value}
    if not document_id:
        return {**base, "answer": t("notice.select_document"), "awaiting_input": False}
    if document_id != notice.get("document_id"):
        notice = {"document_id": document_id, "stage": "none"}
    if notice.get("stage", "none") in ("none", "awaiting_review", "reviewed"):
        return {**base, **await _extract(turn, state, notice)}
    return {**base, "notice": notice}  # explained and later: collect_reasons continues


async def _extract(turn: TurnContext, state: MainState, notice: dict) -> dict:
    await turn.emit("notice.analysis.requested", {"document_id": notice["document_id"]},
                    actor_type="agent", data_classification="internal")
    result = await turn.deps.tools.execute(
        "extract_notice_content", {"document_id": notice["document_id"]},
        tool_context(turn, state))
    if result.status != "success":
        key = _TOOL_ERROR_TEXT.get(result.error_code or "", "errors.tool_failed")
        return {"answer": t(key), "notice": {}, "awaiting_input": False}
    content = NoticeContent.model_validate(result.facts)
    await turn.emit("notice.content.extracted",
                    {"is_notice": content.is_notice,
                     "legal_remedy_status": content.legal_remedy_status},
                    actor_type="agent", data_classification="internal",
                    model_route="PRIVATE_DATA")
    if not content.is_notice:
        return {"answer": t("notice.not_a_notice"), "notice": {}, "awaiting_input": False}
    notice.update(stage="awaiting_review", content=content.model_dump(mode="json"))
    pending = PendingAction(
        confirmation_id=uuid4().hex, kind="data_review", tool_name=None, args={},
        summary=t("notice.review_summary"),
        data={"fields": review_fields(content), "return_to": "notice_after_review",
              "on_reject": "notice.review_rejected"})
    return {"notice": notice, "pending": pending.model_dump()}


_FRIST = re.compile(r"^###\s*Frist\b.*?(?=^###\s|\Z)", re.MULTILINE | re.DOTALL)


def deadline_section(result: DeadlineResult) -> str:
    """Rendered by code only, so no model can alter the date."""
    if result.status == "calculated" and result.deadline:
        body = t("notice.deadline_calculated", date=result.deadline.strftime("%d.%m.%Y"),
                 rule=result.rule or "")
    else:
        body = t(f"notice.deadline_{result.reason or 'no_start_date'}")
    return f"### Frist\n{body}"


def compose_explanation(model_answer: str, result: DeadlineResult) -> str:
    text = _FRIST.sub("", model_answer).strip()
    return (f"{text}\n\n{deadline_section(result)}\n\n_{t('disclaimer.legal')}_\n\n"
            f"{t('notice.offer_objection')}")


async def notice_after_review(state: MainState, runtime: Runtime[TurnContext],
                              config: RunnableConfig) -> dict:
    """Applies the person's corrections, calculates the deadline, explains the notice."""
    turn = runtime.context
    decision = state.get("decision") or {}
    fields = (decision.get("data") or {}).get("fields") or {}
    confirmed, changed = apply_corrections(fields, decision.get("corrections") or {})
    await turn.emit("notice.data.confirmed", {"corrected_fields": changed},
                    actor_type="customer", data_classification="internal")
    notice = {**_notice(state), "confirmed": confirmed}
    deadline_result = await turn.deps.tools.execute(
        "calculate_deadline",
        {k: confirmed.get(k) for k in ("dispatch_date", "received_date",
                                       "legal_remedy_status")},
        tool_context(turn, state))
    result = DeadlineResult.model_validate(deadline_result.facts) \
        if deadline_result.status == "success" else DeadlineResult(
            status="not_determinable", deadline=None, rule=None, steps=[],
            reason="no_start_date")
    content = notice.get("content") or {}
    rag = await run_rag(turn, RagRequest(
        question=f"Erkläre diesen Bescheid: {content.get('subject') or ''} – "
                 f"{confirmed.get('decision') or content.get('decision') or ''}",
        history=[], collection="legal_knowledge", use_case=UseCase.NOTICE_OBJECTION,
        extra_facts={"notice": {**content, **confirmed},
                     "deadline": result.model_dump(mode="json")},
        answer_instructions=NOTICE_EXPLAIN_INSTRUCTIONS), config)
    if rag.status == "insufficient":
        model_answer, sources = t("rag.insufficient"), []
    else:
        cited = validate_citations(rag.answer, rag.sources).cited
        model_answer = rag.answer
        sources = select_displayed_sources(rag.sources, cited)
    notice.update(stage="explained", deadline=result.model_dump(mode="json"),
                  sources=[s.model_dump() for s in rag.sources])
    return {"notice": notice, "decision": None, "awaiting_input": True,
            "active_use_case": UseCase.NOTICE_OBJECTION.value,
            "answer": compose_explanation(model_answer, result),
            "sources": [s.model_dump() for s in sources],
            "rag_trace": rag.trace.model_dump(),
            "tool_results": [deadline_result.model_dump(mode="json")]}


class ReasonCollection(BaseModel):
    reasons: list[str]
    ready: bool
    question: str | None = None


MAX_REASON_ROUNDS = 3


async def _profile(turn: TurnContext, person_id: str):
    async with turn.deps.session_factory() as session:
        return await ProfileRepository(session).get(person_id)


async def collect_reasons(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    """Collects objection reasons (max three rounds), then renders the draft and asks
    for confirmation before anything is saved."""
    turn = runtime.context
    notice = _notice(state)
    rounds = int(notice.get("reason_rounds", 0)) + 1
    users = [m for m in state.get("messages", []) if isinstance(m, HumanMessage)][-6:]
    known = list(notice.get("reasons") or [])
    out = await turn.gateway.structured(
        role_for(UseCase.NOTICE_OBJECTION, "reasons"), ReasonCollection,
        [SystemMessage(REASONS_PROMPT),
         HumanMessage(f"Bescheid: {(notice.get('content') or {}).get('decision')}\n"
                      f"Bisher genannte Gründe: {known}\nNachrichten:\n"
                      + "\n".join(f"- {wrap_user(str(m.content))}" for m in users))],
        purpose="reasons", usage=turn.usage)
    reasons = list(dict.fromkeys([*known, *[r.strip() for r in out.reasons if r.strip()]]))
    notice.update(reasons=reasons, reason_rounds=rounds)
    base = {"active_use_case": UseCase.NOTICE_OBJECTION.value}
    if not out.ready and rounds < MAX_REASON_ROUNDS:
        notice["stage"] = "collecting_reasons"
        return {**base, "notice": notice, "awaiting_input": True,
                "answer": out.question or t("notice.ask_reason")}
    if not reasons:
        notice.update(stage="explained", reason_rounds=0)
        return {**base, "notice": notice, "awaiting_input": False,
                "answer": t("notice.no_reasons")}
    person = await _profile(turn, state["insured_person_id"])
    content = {**(notice.get("content") or {}), **(notice.get("confirmed") or {})}
    sources = [Source.model_validate(x) for x in (notice.get("sources") or [])][:3]
    deadline = DeadlineResult.model_validate(notice["deadline"]) if notice.get("deadline") \
        else None
    draft = render_objection_draft(person, content, reasons, sources, deadline)
    await turn.emit("objection.draft.created",
                    {"reasons": len(reasons), "sources": len(sources)},
                    actor_type="agent", data_classification="internal")
    pending = PendingAction(
        confirmation_id=uuid4().hex, kind="action", tool_name="create_objection_draft",
        args={"draft": draft.model_dump(), "notice_document_id": notice["document_id"]},
        summary=t("notice.save_summary"),
        data={"title": draft.title, "preview": draft.body_markdown,
              "return_to": "notice_after_save"})
    notice.update(stage="draft_pending", draft=draft.model_dump(), reason_rounds=0)
    return {**base, "notice": notice, "pending": pending.model_dump(),
            "awaiting_input": False}


async def notice_after_save(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    """After the confirmed save: mark the flow saved only if the tool succeeded."""
    notice = _notice(state)
    last = (state.get("tool_results") or [{}])[-1]
    saved = last.get("tool_name") == "create_objection_draft" and last.get("status") == \
        "success"
    notice["stage"] = "saved" if saved else "explained"
    if saved:
        notice["saved_document_id"] = (last.get("facts") or {}).get("document_id")
    return {"notice": notice, "decision": None, "awaiting_input": False}


def _after_start(state: MainState) -> str:
    if state.get("answer") or state.get("pending"):
        return "end"
    return "reasons"


def build_notice_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("notice_start", guard_node(notice_start))
    g.add_node("collect_reasons", guard_node(collect_reasons))
    g.add_edge(START, "notice_start")
    g.add_conditional_edges("notice_start", _after_start,
                            {"end": END, "reasons": "collect_reasons"})
    g.add_edge("collect_reasons", END)
    return g.compile()
