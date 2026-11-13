from typing import Any

import structlog

from .context import EventContext
from .envelope import EventEnvelope
from .publishers import EventPublisher, EventPublishError

logger = structlog.get_logger(__name__)


async def emit(
    ctx: EventContext,
    publisher: EventPublisher,
    event_type: str,
    payload: dict[str, Any],
    *,
    actor_type: str,
    data_classification: str,
    required: bool = False,
    **optional: Any,
) -> EventEnvelope:
    """Create and publish an event. Optional events log and continue on failure."""
    event = ctx.new_event(
        event_type, payload, actor_type=actor_type,
        data_classification=data_classification, **optional,
    )
    try:
        await publisher.publish(event)
    except EventPublishError as exc:
        if required:
            raise
        logger.warning("event_publish_failed", event_type=event_type, error=str(exc))
    return event
