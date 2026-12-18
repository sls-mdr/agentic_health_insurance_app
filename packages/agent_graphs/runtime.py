from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any

from app_settings import Settings
from event_contracts import EventContext, TransactionalEventPublisher
from model_gateway import ModelGateway, UsageRecord
from tool_contracts import ToolRegistry

if TYPE_CHECKING:
    from rag.store import KnowledgeStore


@dataclass
class GraphDeps:
    gateway: ModelGateway
    tools: ToolRegistry
    publisher: TransactionalEventPublisher
    session_factory: Any
    store: "KnowledgeStore | None"
    settings: Settings
    travel: Any = None  # appointments TravelProvider (external routing), one per process
    # person_id -> last travel result; shared so a rebuilt AppointmentService finds it
    travel_cache: dict[str, Any] = field(default_factory=dict)


@dataclass
class TurnContext:
    """Per-turn LangGraph runtime context (never checkpointed)."""

    events: EventContext
    usage: list[UsageRecord]
    today: date
    deps: GraphDeps
    gateway: ModelGateway = field(init=False)

    def __post_init__(self) -> None:
        self.gateway = self.deps.gateway.with_usage_hook(self._on_usage)

    async def _on_usage(self, record: UsageRecord) -> None:
        await self.emit("model.usage.recorded",
                        {"model": record.model, "purpose": record.purpose,
                         "prompt_tokens": record.prompt_tokens,
                         "completion_tokens": record.completion_tokens,
                         "cost_usd": record.cost_usd},
                        actor_type="agent", data_classification="internal",
                        model_route=record.role.value)

    async def emit(self, event_type: str, payload: dict, *, actor_type: str,
                   data_classification: str, required: bool = False, **optional: Any):
        from event_contracts import emit

        return await emit(self.events, self.deps.publisher, event_type, payload,
                          actor_type=actor_type, data_classification=data_classification,
                          required=required, **optional)
