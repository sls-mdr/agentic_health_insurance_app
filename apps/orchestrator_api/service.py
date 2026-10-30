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
from data_access import ConversationRepository, ProfileRepository
from data_access.models import Message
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
from security.rate_limit import RateLimiter

logger = structlog.get_logger(__name__)

STEP_LABELS: dict[str, str] = {
    "begin_turn": "Nachricht empfangen",
    "validate_input": "Eingabe wird geprüft",
    "safety": "Sicherheitsprüfung",
    "route_intent": "Anliegen wird erkannt",
    "benefit_history": "Leistungen werden abgefragt",
    "care_guidance": "Pflegeberatung",
    "care_rag": "Pflegewissen wird durchsucht",
    "answer_with_tools": "Leistungsdaten werden ausgewertet",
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


class ChatService:
    def __init__(self, graph: Any, deps: GraphDeps, session_factory: Any,
                 today: Callable[[], date] = date.today,
                 rate_limiter: RateLimiter | None = None) -> None:
        self._graph = graph
        self._deps = deps
        self._session_factory = session_factory
        self._today = today
        self._locks: dict[str, asyncio.Lock] = {}
        self._limiter = rate_limiter or RateLimiter(deps.settings.rate_limit_capacity,
                                                    deps.settings.rate_limit_refill_per_s)

    async def list_profiles(self):
        async with self._session_factory() as s:
            return await ProfileRepository(s).list_profiles()

    async def create_session(self, person_id: str) -> SessionInfo:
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

    async def authorize(self, session_id: str, insured_person_id: str) -> SessionInfo:
        """Runs before any graph work: 404 unknown session, 403 foreign profile, 429."""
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
        if not self._limiter.allow(session_id):
            raise RateLimited(session_id)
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

    async def start_confirmation(self, req: ConfirmRequest) -> AsyncIterator[dict]:
        """Validate that exactly this confirmation is pending, then return the stream.

        A per-conversation lock is held until the stream ends, so a double click
        sees no pending confirmation and gets ConfirmationNotPending (HTTP 409).
        """
        info = await self.authorize(req.session_id, req.insured_person_id)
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
        config = {"configurable": {"thread_id": info.conversation_id}}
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
    return Confirmation(confirmation_id=pending["confirmation_id"], kind=pending["kind"],
                        summary=pending["summary"], data=pending.get("data") or {})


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
