"""Shared builder for graph and API tests: scripted models, in-memory events,
SQLite seeded with the real dataset, and an in-memory checkpointer."""

from datetime import date
from typing import Any
from uuid import uuid4

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from agent_graphs.main_graph import build_main_graph
from agent_graphs.runtime import GraphDeps, TurnContext
from agent_graphs.tools import build_tool_registry
from app_settings import Settings
from appointments.seed_hamburg import seed_appointments
from appointments.tables import appointments_metadata
from data_access.models import Base
from event_contracts import EventContext, EventEnvelope, InMemoryEventPublisher
from infra.seed.dataset import build_dataset, load_dataset
from model_gateway import ModelGateway, ModelRegistry, ModelRole, ModelSpec
from security.safety_rules import SafetyVerdict
from tests.fakes import FakeChatModel

TODAY = date(2026, 10, 30)
SAFE = SafetyVerdict(crisis=False, injection=False, other_person_data=False, reason="ok")


class GraphEnv:
    def __init__(self, settings: Settings, session_factory: async_sessionmaker, engine) -> None:
        self.settings = settings
        self.engine = engine
        self.session_factory = session_factory
        self.publisher = InMemoryEventPublisher()
        self.fakes: dict[ModelRole, FakeChatModel] = {}
        self.gateway = ModelGateway(ModelRegistry(settings), self._factory)
        self.deps = GraphDeps(gateway=self.gateway, tools=build_tool_registry(),
                              publisher=self.publisher, session_factory=session_factory,
                              store=None, settings=settings)
        self.checkpointer = InMemorySaver()
        self.graph = build_main_graph(self.deps, self.checkpointer)
        self.last_turn: TurnContext | None = None

    @classmethod
    async def create(cls, settings: Settings) -> "GraphEnv":
        engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool,
                                     connect_args={"check_same_thread": False})
        # appointments tables of the main schema (the package's `person` shell is not used)
        tables = [t for t in appointments_metadata.sorted_tables if t.name != "person"]
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.run_sync(lambda c: appointments_metadata.create_all(c, tables=tables))
        factory = async_sessionmaker(engine, expire_on_commit=False)
        async with factory() as session:
            await load_dataset(session, build_dataset())
            await seed_appointments(session, person_rows=False)
            await session.commit()
        return cls(settings, factory, engine)

    def _factory(self, spec: ModelSpec) -> FakeChatModel:
        if spec.role not in self.fakes:
            self.script(spec.role, [])
        return self.fakes[spec.role]

    def script(self, role: ModelRole, outputs: list[Any], *, safety: bool = True) -> None:
        """Script a role. With safety=True the safety classifier answers 'all clear'
        whenever the next scripted output is not a SafetyVerdict."""
        defaults = {SafetyVerdict: SAFE} if safety else {}
        self.fakes[role] = FakeChatModel(outputs, default_structured=defaults)

    def new_turn(self, person: str, conversation_id: str) -> TurnContext:
        events = EventContext(correlation_id=uuid4().hex, conversation_id=conversation_id,
                              insured_person_id=person)
        self.last_turn = TurnContext(events=events, usage=[], today=TODAY, deps=self.deps)
        return self.last_turn

    async def run(self, text: str, *, person: str = "P001",
                  conversation_id: str = "conv-1", **extra: Any) -> dict:
        turn = self.new_turn(person, conversation_id)
        config = {"configurable": {"thread_id": conversation_id}}
        state_in = {"messages": [HumanMessage(text)], "insured_person_id": person,
                    "conversation_id": conversation_id, **extra}
        await self.graph.ainvoke(state_in, config=config, context=turn)
        return (await self.graph.aget_state(config)).values

    def events(self) -> list[EventEnvelope]:
        return list(self.publisher.events)

    def event_types(self) -> list[str]:
        return [e.event_type for e in self.publisher.events]

    def causation_is_linear(self) -> bool:
        ev = self.publisher.events
        return bool(ev) and ev[0].causation_id is None and all(
            b.causation_id == a.event_id for a, b in zip(ev, ev[1:]))

    def model_calls(self) -> int:
        return sum(len(f.calls) for f in self.fakes.values())

    async def close(self) -> None:
        await self.engine.dispose()


# --- confirmation helpers (M1 Task 1.4) ---------------------------------------------

async def _resume(self: GraphEnv, confirmation_id: str, decision: str, *,
                  corrections: dict | None = None, conversation_id: str = "conv-1",
                  person: str = "P001") -> dict:
    from langgraph.types import Command

    config = {"configurable": {"thread_id": conversation_id}}
    state = (await self.graph.aget_state(config)).values
    turn = self.new_turn(person, conversation_id)
    turn.events.correlation_id = state.get("correlation_id", turn.events.correlation_id)
    resume = {"confirmation_id": confirmation_id, "decision": decision,
              "corrections": corrections or {}}
    await self.graph.ainvoke(Command(resume=resume), config=config, context=turn)
    return (await self.graph.aget_state(config)).values


def _event(self: GraphEnv, event_type: str) -> EventEnvelope:
    return next(e for e in self.publisher.events if e.event_type == event_type)


GraphEnv.resume = _resume
GraphEnv.event = _event


# --- RAG helpers (M2 Task 2.6) --------------------------------------------------------

def _route_to(self: GraphEnv, intent, confidence: float = 0.9) -> None:
    from agent_graphs.nodes.route_intent import RouteDecision

    self.script(ModelRole.PRIVATE_DATA, [RouteDecision(intent=intent, confidence=confidence)])


def _messages_sent_to(self: GraphEnv, *roles: ModelRole) -> list:
    return [m for role in roles if role in self.fakes
            for call in self.fakes[role].calls for m in call]


def script_care_rag(env: GraphEnv, answer: str = "Pflegeberatung steht Ihnen zu [1].") -> None:
    from langchain_core.messages import AIMessage

    from agent_graphs.subgraphs.care_guidance import CareExtraction
    from domain.care import CareSlots
    from rag.graph import ContextGrade, QueryVariants

    complete = CareSlots(care_role="self", support_need="Waschen", has_care_level=True)
    env.script(ModelRole.CLOUD_STANDARD, [
        CareExtraction(slots=complete),
        QueryVariants(variants=["Pflegeberatung Anspruch", "Beratung Pflege Angehörige",
                                "§ 7a SGB XI"]),
        ContextGrade(sufficient=True, reason="ok")])
    env.script(ModelRole.CLOUD_REASONING, [AIMessage(answer)])


GraphEnv.route_to = _route_to
GraphEnv.messages_sent_to = _messages_sent_to
