"""Publish audit_outbox to Kafka, oldest event first.

Each event has its own transaction: lock the row, send, mark it as published. A crash between
sending and marking sends the event again (at-least-once). A failed event blocks the later
ones, so the order is kept. Run exactly one instance. Database errors end the process;
Compose restarts it.
"""

import asyncio
from datetime import UTC, datetime
from typing import Literal

import structlog
from aiokafka.errors import KafkaError

from data_access import OutboxRepository, make_engine, make_session_factory
from event_contracts import (
    EventEnvelope,
    EventPublisher,
    EventPublishError,
    KafkaEventPublisher,
)
from outbox_worker.settings import OutboxSettings

logger = structlog.get_logger(__name__)

IDLE_S = 0.5
RETRY_S = 2.0


async def publish_next(session_factory,
                       publisher: EventPublisher) -> Literal["published", "empty", "failed"]:
    async with session_factory() as session, session.begin():
        row = await OutboxRepository(session).next_pending()
        if row is None:
            return "empty"
        row.attempts += 1
        log = logger.bind(event_type=row.event_type, outbox_id=row.id, attempts=row.attempts)
        try:
            await publisher.publish(EventEnvelope.model_validate(row.envelope))
        except EventPublishError as exc:
            row.last_error = type(exc).__name__
            log.warning("outbox_publish_failed", error=str(exc))
            return "failed"
        row.published_at = datetime.now(UTC)
        row.last_error = None
    log.info("outbox_published")
    return "published"


async def _pause(seconds: float, stop: asyncio.Event) -> None:
    try:
        await asyncio.wait_for(stop.wait(), seconds)
    except TimeoutError:
        pass


async def _connect(bootstrap: str, stop: asyncio.Event) -> KafkaEventPublisher | None:
    """Retry until Kafka is reachable; None when asked to stop first."""
    while not stop.is_set():
        # No own send timeout: cancelled sends would pile up as copies in the producer.
        publisher = KafkaEventPublisher(bootstrap, send_timeout_s=None)
        try:
            await publisher.start()
            return publisher
        except (KafkaError, OSError) as exc:
            logger.warning("outbox_kafka_unavailable", error=type(exc).__name__)
            await publisher.stop()
            await _pause(RETRY_S, stop)
    return None


async def run(settings: OutboxSettings, stop: asyncio.Event | None = None) -> None:
    stop = stop or asyncio.Event()
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    publisher = None
    try:
        publisher = await _connect(settings.kafka_bootstrap, stop)
        if publisher is None:
            return
        logger.info("outbox_worker_started")
        while not stop.is_set():
            result = await publish_next(factory, publisher)
            if result != "published":
                await _pause(IDLE_S if result == "empty" else RETRY_S, stop)
    finally:
        if publisher is not None:
            await publisher.stop()
        await engine.dispose()
