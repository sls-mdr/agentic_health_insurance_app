from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel


class EventEnvelope(BaseModel):
    event_id: str
    event_type: str
    event_version: int = 1
    occurred_at: datetime
    correlation_id: str
    causation_id: str | None
    conversation_id: str
    insured_person_id: str | None
    use_case: str | None
    actor_type: Literal["customer", "agent", "system", "tool"]
    source_service: str = "orchestrator-api"
    data_classification: Literal["public", "internal", "personal", "sensitive"]
    payload: dict[str, Any]
    model_route: str | None = None
    tool_name: str | None = None
    idempotency_key: str | None = None
    consent_reference: str | None = None
    confirmation_reference: str | None = None
    status: str | None = None
    error_code: str | None = None
    summary: str | None = None  # German one-liner for people (summaries.describe)
