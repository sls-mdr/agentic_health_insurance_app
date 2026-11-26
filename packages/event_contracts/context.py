from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from .envelope import EventEnvelope
from .summaries import describe


class EventContext:
    """Per-turn context that chains events via causation_id."""

    def __init__(
        self,
        *,
        correlation_id: str,
        conversation_id: str,
        insured_person_id: str | None,
        use_case: str | None = None,
        last_event_id: str | None = None,
    ) -> None:
        self.correlation_id = correlation_id
        self.conversation_id = conversation_id
        self.insured_person_id = insured_person_id
        self.use_case = use_case
        self.last_event_id = last_event_id

    def new_event(
        self,
        event_type: str,
        payload: dict[str, Any],
        *,
        actor_type: str,
        data_classification: str,
        **optional: Any,
    ) -> EventEnvelope:
        use_case = optional.pop("use_case", self.use_case)
        if "summary" not in optional:
            context = {"tool_name": optional.get("tool_name"), "use_case": use_case}
            optional["summary"] = describe(event_type, {**context, **payload})
        event = EventEnvelope(
            event_id=uuid4().hex,
            event_type=event_type,
            occurred_at=datetime.now(UTC),
            correlation_id=self.correlation_id,
            causation_id=self.last_event_id,
            conversation_id=self.conversation_id,
            insured_person_id=self.insured_person_id,
            use_case=use_case,
            actor_type=actor_type,  # type: ignore[arg-type]
            data_classification=data_classification,  # type: ignore[arg-type]
            payload=payload,
            **optional,
        )
        self.last_event_id = event.event_id
        return event
