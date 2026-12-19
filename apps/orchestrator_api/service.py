import asyncio
import time
from collections.abc import AsyncIterator, Callable
from datetime import date
from typing import Any
from uuid import uuid4

import structlog
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from agent_graphs.runtime import GraphDeps, TurnContext
from data_access import ConversationRepository, DocumentRepository, ProfileRepository
from data_access.models import Document, Message
from domain import DocumentSummary
from domain.documents import UnreadableDocument, extract_text
from domain.texts import t
from event_contracts import EventContext, emit
from orchestrator_api.contracts import (
    ChatRequest,
    ChatResponse,
    Confirmation,
    ConfirmRequest,
    ErrorLine,
    FinalLine,
    GraphStep,
    SessionInfo,
    StepLine,
    Usage,
)
from security.input_validation import validate_upload
from security.rate_limit import RateLimiter
from security.safety_rules import detect_injection

logger = structlog.get_logger(__name__)

STEP_LABELS: dict[str, str] = {
    "begin_turn": "Nachricht empfangen",
    "validate_input": "Eingabe wird geprüft",
    "safety": "Sicherheitsprüfung",
    "route_intent": "Anliegen wird erkannt",
    "benefit_history": "Leistungen werden abgefragt",
    "care_guidance": "Pflegeberatung",
    "care_accept": "Pflegeanfrage angenommen",
    "care_collect": "Ihre Situation wird erfasst",
    "care_rag_answer": "Pflegewissen wird durchsucht",
    "care_offer": "Rückruf wird angeboten",
    "care_callback": "Rückruf wird vorbereitet",
    "notice_objection": "Bescheid",
    "notice_start": "Bescheid wird gelesen",
    "notice_after_review": "Ihre Angaben werden übernommen",
    "collect_reasons": "Ihre Gründe werden erfasst",
    "notice_after_save": "Entwurf wird abgelegt",
    "master_data_change": "Stammdaten",
    "master_data_collect": "Ihre Stammdaten werden geprüft",
    "answer_with_tools": "Leistungsdaten werden ausgewertet",
    "benefit_empty_check": "Ergebnis wird geprüft",
    "fallback": "Antwort wird vorbereitet",
    "prepare_confirmation": "Bestätigung wird vorbereitet",
    "await_confirmation": "Warte auf Ihre Bestätigung",
    "execute_confirmed": "Aktion wird ausgeführt",
    "finalize": "Antwort wird erstellt",
}


RAG_STEP_LABELS: dict[str, str] = {
    "contextualize": "Frage wird umformuliert",
    "translate_query": "Suchvarianten werden erzeugt",
    "retrieve": "Quellen werden gesucht",
    "fuse_and_dedupe": "Treffer werden zusammengeführt",
    "grade_context": "Treffer werden geprüft",
    "answer_with_citations": "Antwort wird formuliert",
}


class NotFound(Exception):
    pass


class ConfirmationNotPending(Exception):
    pass


class ForeignProfile(Exception):
    pass


class RateLimited(Exception):
    pass


class UploadRejected(Exception):
    def __init__(self, status: int, code: str) -> None:
        super().__init__(code)
        self.status = status
        self.code = code


class ChatService:
    def __init__(self, graph: Any, deps: GraphDeps, session_factory: Any,
                 today: Callable[[], date] = date.today,
                 rate_limiter: RateLimiter | None = None,
                 ip_rate_limiter: RateLimiter | None = None) -> None:
        self._graph = graph
        self._deps = deps
        self._session_factory = session_factory
        self._today = today
        self._locks: dict[str, asyncio.Lock] = {}
        settings = deps.settings
        # per insured person, not per session: a new session must not reset the limit
        self._limiter = rate_limiter or RateLimiter(settings.rate_limit_capacity,
                                                    settings.rate_limit_refill_per_s)
        # per client IP: cycling through profiles or sessions does not escape it
        self._ip_limiter = ip_rate_limiter or RateLimiter(settings.rate_limit_ip_capacity,
                                                          settings.rate_limit_ip_refill_per_s)

    async def list_profiles(self):
        async with self._session_factory() as s:
            return await ProfileRepository(s).list_profiles()

    def _check_ip(self, client_ip: str | None) -> None:
        if client_ip is not None and not self._ip_limiter.allow(client_ip):
            raise RateLimited(client_ip)

    async def create_session(self, person_id: str, client_ip: str | None = None) -> SessionInfo:
        self._check_ip(client_ip)
        async with self._session_factory() as s:
            if await ProfileRepository(s).get(person_id) is None:
                raise NotFound(person_id)
            info = SessionInfo(session_id=uuid4().hex, conversation_id=uuid4().hex,
                               insured_person_id=person_id)
            await ConversationRepository(s).create(info.session_id, info.conversation_id,
                                                   person_id)
            await s.commit()
            return info

    async def get_session(self, session_id: str) -> SessionInfo | None:
        async with self._session_factory() as s:
            row = await ConversationRepository(s).get_by_session(session_id)
        if row is None:
            return None
        return SessionInfo(session_id=row.session_id, conversation_id=row.conversation_id,
                           insured_person_id=row.insured_person_id)

    async def list_documents(self, session_id: str) -> list[DocumentSummary]:
        info = await self.get_session(session_id)
        if info is None:
            raise NotFound(session_id)
        async with self._session_factory() as s:
            return await DocumentRepository(s).list_for(info.insured_person_id)

    async def upload_document(self, session_id: str, insured_person_id: str, filename: str,
                              content_type: str, data: bytes,
                              client_ip: str | None = None) -> DocumentSummary:
        """Validate, extract, screen and store an uploaded notice (Spec 4.8, design 6.1)."""
        info = await self.authorize(session_id, insured_person_id, client_ip)
        ctx = EventContext(correlation_id=uuid4().hex, conversation_id=info.conversation_id,
                           insured_person_id=info.insured_person_id)
        problem = validate_upload(filename, content_type, len(data))
        if problem is not None:
            await emit(ctx, self._deps.publisher, "input.validation.failed",
                       {"code": problem.code, "kind": "upload"}, actor_type="system",
                       data_classification="internal", error_code=problem.code)
            raise UploadRejected(400, problem.code)
        try:
            text = extract_text(filename, data)
        except UnreadableDocument:
            raise UploadRejected(422, "unreadable") from None
        if detect_injection(text):
            await emit(ctx, self._deps.publisher, "security.injection.detected",
                       {"source": "upload"}, actor_type="system",
                       data_classification="internal")
            raise UploadRejected(422, "suspicious_content")
        doc_id = f"U-{uuid4().hex[:10]}"
        async with self._session_factory() as s:
            await DocumentRepository(s).add(Document(
                id=doc_id, person_id=info.insured_person_id, kind="notice",
                title=filename[:120], content_text=text, source="upload",
                metadata_={"content_type": content_type, "bytes": len(data)}))
            await s.commit()
            summary = next(d for d in await DocumentRepository(s).list_for(
                info.insured_person_id) if d.id == doc_id)
        await emit(ctx, self._deps.publisher, "document.uploaded",
                   {"document_id": doc_id, "chars": len(text)}, actor_type="customer",
                   data_classification="sensitive")
        return summary

    async def authorize(self, session_id: str, insured_person_id: str,
                        client_ip: str | None = None) -> SessionInfo:
        """Runs before any graph work: 429 per IP, 404 unknown session, 403 foreign profile,
        429 per insured person."""
        self._check_ip(client_ip)
        info = await self.get_session(session_id)
        if info is None:
            raise NotFound(session_id)
        if info.insured_person_id != insured_person_id:
            ctx = EventContext(correlation_id=uuid4().hex, conversation_id=info.conversation_id,
                               insured_person_id=info.insured_person_id)
            await emit(ctx, self._deps.publisher, "security.foreign_profile.denied",
                       {"source": "session_check"}, actor_type="system",
                       data_classification="internal")
            raise ForeignProfile(session_id)
        if not self._limiter.allow(info.insured_person_id):
            raise RateLimited(info.insured_person_id)
        return info

    async def stream_message(self, req: ChatRequest) -> AsyncIterator[dict]:
        info = await self.get_session(req.session_id)
        if info is None:
            raise NotFound(req.session_id)
        await self._store(info.conversation_id, "user", req.message, None)
        turn = TurnContext(
            events=EventContext(correlation_id=uuid4().hex,
                                conversation_id=info.conversation_id,
                                insured_person_id=info.insured_person_id),
            usage=[], today=self._today(), deps=self._deps)
        state_in = {"messages": [HumanMessage(req.message)],
                    "insured_person_id": info.insured_person_id,
                    "conversation_id": info.conversation_id,
                    "document_id": req.document_id}
        async for line in self._run(state_in, info, turn):
            yield line

    async def start_confirmation(self, req: ConfirmRequest,
                                 client_ip: str | None = None) -> AsyncIterator[dict]:
        """Validate that exactly this confirmation is pending, then return the stream.

        A per-conversation lock is held until the stream ends, so a double click
        sees no pending confirmation and gets ConfirmationNotPending (HTTP 409).
        """
        info = await self.authorize(req.session_id, req.insured_person_id, client_ip)
        lock = self._locks.setdefault(info.conversation_id, asyncio.Lock())
        await lock.acquire()
        try:
            config = {"configurable": {"thread_id": info.conversation_id}}
            snapshot = await self._graph.aget_state(config)
            pending = snapshot.values.get("pending") or {}
            if ("await_confirmation" not in snapshot.next
                    or pending.get("confirmation_id") != req.confirmation_id):
                raise ConfirmationNotPending(req.confirmation_id)
        except BaseException:
            lock.release()
            raise
        turn = TurnContext(
            events=EventContext(
                correlation_id=snapshot.values.get("correlation_id") or uuid4().hex,
                conversation_id=info.conversation_id,
                insured_person_id=info.insured_person_id),
            usage=[], today=self._today(), deps=self._deps)
        resume = {"confirmation_id": req.confirmation_id, "decision": req.decision,
                  "corrections": req.corrections}

        async def stream() -> AsyncIterator[dict]:
            try:
                async for line in self._run(Command(resume=resume), info, turn):
                    yield line
            finally:
                lock.release()

        return stream()

    async def _run(self, graph_input: Any, info: SessionInfo,
                   turn: TurnContext) -> AsyncIterator[dict]:
        # run_name and metadata only show in LangSmith traces (observability.tracing)
        config = {"configurable": {"thread_id": info.conversation_id},
                  "run_name": "chat_turn",
                  "metadata": {"conversation_id": info.conversation_id,
                               "correlation_id": turn.events.correlation_id}}
        steps: list[GraphStep] = []
        try:
            last = time.monotonic()
            async for _ns, mode, data in self._graph.astream(
                graph_input, config=config, context=turn,
                stream_mode=["updates", "custom"], subgraphs=True,
            ):
                now = time.monotonic()
                for step in _steps_from_chunk(mode, data, int((now - last) * 1000)):
                    steps.append(step)
                    yield StepLine(step=step).model_dump(mode="json")
                last = now
            snapshot = await self._graph.aget_state(config)
            state = snapshot.values
            response = ChatResponse(
                conversation_id=info.conversation_id,
                answer=state.get("answer") or "",
                sources=state.get("sources") or [],
                tool_results=state.get("tool_results") or [],
                steps=steps,
                usage=Usage.from_records(turn.usage),
                pending_confirmation=_pending_confirmation(snapshot),
                rag_trace=state.get("rag_trace"),
                blocked=bool(state.get("blocked")),
            )
            await self._store(info.conversation_id, "assistant", response.answer,
                              response.model_dump(mode="json"))
            yield FinalLine(response=response).model_dump(mode="json")
        except Exception:
            logger.exception("chat_turn_failed", conversation_id=info.conversation_id)
            yield ErrorLine(code="internal", message=t("errors.internal")).model_dump()

    async def _store(self, conversation_id: str, role: str, content: str,
                     response_json: dict | None) -> None:
        async with self._session_factory() as s:
            s.add(Message(conversation_id=conversation_id, role=role, content=content,
                          response_json=response_json))
            await s.commit()


def _pending_confirmation(snapshot: Any) -> Confirmation | None:
    pending = snapshot.values.get("pending")
    if not pending or "await_confirmation" not in snapshot.next:
        return None
    internal = {"return_to", "on_reject", "lang", "preface"}  # routing hints, not for the person
    data = {k: v for k, v in (pending.get("data") or {}).items() if k not in internal}
    return Confirmation(confirmation_id=pending["confirmation_id"], kind=pending["kind"],
                        summary=pending["summary"], data=data)


def _steps_from_chunk(mode: str, data: Any, duration_ms: int) -> list[GraphStep]:
    if mode == "custom":
        data = data if isinstance(data, dict) else {"value": data}
        node = str(data.get("rag_step") or data.get("node") or "info")
        label = RAG_STEP_LABELS.get(node) or STEP_LABELS.get(node, node)
        return [GraphStep(node=node, label=label, status="info", duration_ms=None,
                          detail=data.get("detail") or {})]
    steps = []
    for node in data:
        if node.startswith("__"):
            continue
        label = STEP_LABELS.get(node) or RAG_STEP_LABELS.get(node, node)
        steps.append(GraphStep(node=node, label=label,
                               status="completed", duration_ms=duration_ms))
    return steps
