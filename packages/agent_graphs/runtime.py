from dataclasses import dataclass
from datetime import date
from typing import TYPE_CHECKING, Any

from app_settings import Settings
from event_contracts import EventContext, EventPublisher
from model_gateway import ModelGateway, UsageRecord
from tool_contracts import ToolRegistry

if TYPE_CHECKING:
    from rag.store import KnowledgeStore


@dataclass
class GraphDeps:
    gateway: ModelGateway
    tools: ToolRegistry
    publisher: EventPublisher
    session_factory: Any
    store: "KnowledgeStore | None"
    settings: Settings


@dataclass
class TurnContext:
    """Per-turn LangGraph runtime context (never checkpointed)."""

    events: EventContext
    usage: list[UsageRecord]
    today: date
    deps: GraphDeps

    async def emit(self, event_type: str, payload: dict, *, actor_type: str,
                   data_classification: str, required: bool = False, **optional: Any):
        from event_contracts import emit

        return await emit(self.events, self.deps.publisher, event_type, payload,
                          actor_type=actor_type, data_classification=data_classification,
                          required=required, **optional)
