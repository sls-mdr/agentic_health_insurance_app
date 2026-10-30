import time
from collections.abc import AsyncIterator, Callable
from datetime import date
from typing import Any
from uuid import uuid4

import structlog
from langchain_core.messages import HumanMessage

from agent_graphs.runtime import GraphDeps, TurnContext
from data_access import ConversationRepository, ProfileRepository
from data_access.models import Message
from domain.texts import t
from event_contracts import EventContext
from orchestrator_api.contracts import (
    ChatRequest,
    ChatResponse,
    ErrorLine,
    FinalLine,
    GraphStep,
    SessionInfo,
    StepLine,
    Usage,
)

logger = structlog.get_logger(__name__)

STEP_LABELS: dict[str, str] = {
    "begin_turn": "Nachricht empfangen",
    "validate_input": "Eingabe wird geprüft",
    "safety": "Sicherheitsprüfung",
    "route_intent": "Anliegen wird erkannt",
    "benefit_history": "Leistungen werden abgefragt",
    "answer_with_tools": "Leistungsdaten werden ausgewertet",
    "fallback": "Antwort wird vorbereitet",
    "finalize": "Antwort wird erstellt",
}


class NotFound(Exception):
    pass


class ChatService:
    def __init__(self, graph: Any, deps: GraphDeps, session_factory: Any,
                 today: Callable[[], date] = date.today) -> None:
        self._graph = graph
        self._deps = deps
        self._session_factory = session_factory
        self._today = today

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
            state = (await self._graph.aget_state(config)).values
            response = ChatResponse(
                conversation_id=info.conversation_id,
                answer=state.get("answer") or "",
                sources=state.get("sources") or [],
                tool_results=state.get("tool_results") or [],
                steps=steps,
                usage=Usage.from_records(turn.usage),
                pending_confirmation=None,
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


def _steps_from_chunk(mode: str, data: Any, duration_ms: int) -> list[GraphStep]:
    if mode == "custom":
        detail = data if isinstance(data, dict) else {"value": data}
        node = str(detail.get("node", "info"))
        return [GraphStep(node=node, label=str(detail.get("label", STEP_LABELS.get(node, node))),
                          status="info", duration_ms=None, detail=detail)]
    steps = []
    for node in data:
        if node.startswith("__"):
            continue
        steps.append(GraphStep(node=node, label=STEP_LABELS.get(node, node),
                               status="completed", duration_ms=duration_ms))
    return steps
