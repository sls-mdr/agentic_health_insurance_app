from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from pydantic import BaseModel

from domain import UseCase
from event_contracts import EventContext, TransactionalEventPublisher


class ToolResult(BaseModel):
    tool_name: str
    status: Literal["success", "error", "rejected"]
    facts: dict[str, Any] = {}
    error_code: str | None = None
    display: Literal["table", "kv", "text"] = "kv"


class ToolError(Exception):
    def __init__(self, code: str, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


@dataclass(frozen=True)
class ToolSpec:
    name: str
    purpose: str
    input_model: type[BaseModel]
    output_model: type[BaseModel]
    use_cases: frozenset[UseCase]
    data_classification: str
    has_side_effect: bool
    timeout_s: float
    error_codes: frozenset[str]
    idempotent: bool
    display: str = "kv"


@dataclass
class ToolCallContext:
    insured_person_id: str
    conversation_id: str
    events: EventContext
    publisher: TransactionalEventPublisher
    session_factory: Any  # async_sessionmaker[AsyncSession] or a test stub
    today: date
    idempotency_key: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)


ToolImpl = Callable[[BaseModel, ToolCallContext], Awaitable[BaseModel]]
