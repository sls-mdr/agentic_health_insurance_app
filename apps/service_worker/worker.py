"""Consume all topics, write the cockpit's read model, then commit the offsets.

Delivery is at-least-once: offsets are committed only after the database commit, and
ServiceRepository.record is idempotent by event_id, so a redelivered event is a no-op.
"""

import asyncio
import json

import structlog
from aiokafka import AIOKafkaConsumer
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from data_access import ServiceRepository, make_engine, make_session_factory
from event_contracts import EventEnvelope, Topic
from service_worker.settings import ServiceSettings

logger = structlog.get_logger(__name__)


def parse(raw: bytes | None) -> EventEnvelope | None:
    try:
        return EventEnvelope.model_validate(json.loads(raw))  # type: ignore[arg-type]
    except (TypeError, ValueError, ValidationError) as exc:  # None value, bad JSON, bad schema
        logger.warning("service_worker_skipped_message", error=type(exc).__name__)
        return None


async def process_batch(records: list[tuple[str, bytes]], session_factory,
                        repo_cls=ServiceRepository,
                        ignored_sources: frozenset[str] = frozenset()) -> int:
    """Store each (topic, value) record; returns how many events were new.
    Events whose source_service is in ignored_sources (test traffic) are skipped."""
    new = 0
    for topic, raw in records:
        event = parse(raw)
        if event is None or event.source_service in ignored_sources:
            continue
        try:
            async with session_factory() as session:
                if await repo_cls(session).record(event, topic):
                    new += 1
                    logger.info("service_worker_event", event_type=event.event_type,
                                topic=topic)
                await session.commit()
        except OperationalError:
            raise  # database unreachable: crash, offsets stay uncommitted, replay after restart
        except SQLAlchemyError as exc:  # this one event can never be stored: skip it
            logger.warning("service_worker_event_rejected", event_id=event.event_id,
                           event_type=event.event_type, topic=topic, error=type(exc).__name__)
    return new


async def run(settings: ServiceSettings, stop: asyncio.Event | None = None) -> None:
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    consumer = AIOKafkaConsumer(
        *[t.value for t in Topic], bootstrap_servers=settings.kafka_bootstrap,
        group_id=settings.service_group_id, auto_offset_reset="earliest",
        enable_auto_commit=False)
    await consumer.start()
    logger.info("service_worker_started", group_id=settings.service_group_id)
    try:
        while stop is None or not stop.is_set():
            batch = await consumer.getmany(timeout_ms=500)
            records = [(tp.topic, r.value) for tp, rs in batch.items() for r in rs]
            if records:
                await process_batch(records, factory,
                                    ignored_sources=settings.ignored_sources)
                await consumer.commit()
    finally:
        await consumer.stop()
        await engine.dispose()
