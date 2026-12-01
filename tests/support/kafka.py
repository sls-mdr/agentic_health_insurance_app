"""Kafka read helpers shared by integration and end-to-end tests."""

import asyncio
import json
import os
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from aiokafka import AIOKafkaConsumer
from aiokafka.admin import AIOKafkaAdminClient

from event_contracts import EventContext, EventEnvelope, Topic

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ["docker", "compose", "-f", "infra/compose/docker-compose.yml", "--env-file", ".env"]


def compose(*args: str, env: dict | None = None) -> None:
    subprocess.run([*COMPOSE, *args], cwd=ROOT, check=True, capture_output=True,
                   env={**os.environ, **(env or {})})


@contextmanager
def kafka_paused() -> Iterator[None]:
    """Kafka does not answer inside the block and always resumes afterwards."""
    compose("pause", "kafka")
    try:
        yield
    finally:
        compose("unpause", "kafka")


DEMO_CHECK_SOURCE = "demo-check"  # the running service-worker ignores these events


class DemoCheckContext(EventContext):
    """Marks every event as test traffic, so it never shows up in the cockpit."""

    def new_event(self, *args, **kwargs) -> EventEnvelope:
        return super().new_event(*args, source_service=DEMO_CHECK_SOURCE, **kwargs)


async def list_topics(settings) -> set[str]:
    admin = AIOKafkaAdminClient(bootstrap_servers=settings.kafka_bootstrap)
    await admin.start()
    try:
        return set(await admin.list_topics())
    finally:
        await admin.close()


async def read_events(settings, topics: list[str], timeout_s: float = 10,
                      until=None) -> list[EventEnvelope]:
    """Read topics from the beginning until `until(events)` is true or the timeout hits."""
    consumer = AIOKafkaConsumer(*topics, bootstrap_servers=settings.kafka_bootstrap,
                                auto_offset_reset="earliest", enable_auto_commit=False)
    await consumer.start()
    events: list[EventEnvelope] = []
    try:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_s
        while loop.time() < deadline:
            batch = await consumer.getmany(timeout_ms=500)
            for records in batch.values():
                events.extend(EventEnvelope.model_validate(json.loads(r.value)) for r in records)
            if until is not None and until(events):
                break
    finally:
        await consumer.stop()
    return events


async def consume_event_ids(topic: str, settings, timeout_s: float = 10) -> set[str]:
    return {e.event_id for e in await read_events(settings, [topic], timeout_s)}


def consume_events(correlation_id: str, settings, timeout_s: float = 15) -> list[EventEnvelope]:
    """All events of one turn across the 6 topics, ordered along the causation chain."""

    def done(evs):
        mine = [e for e in evs if e.correlation_id == correlation_id]
        return any(e.event_type == "assistant.response.sent" for e in mine)

    events = asyncio.run(read_events(settings, [t.value for t in Topic], timeout_s, done))
    return order_by_causation([e for e in events if e.correlation_id == correlation_id])


def order_by_causation(events: list[EventEnvelope]) -> list[EventEnvelope]:
    by_cause = {e.causation_id: e for e in events}
    ordered, current = [], by_cause.get(None)
    while current is not None:
        ordered.append(current)
        current = by_cause.get(current.event_id)
    return ordered if len(ordered) == len(events) else sorted(events, key=lambda e: e.occurred_at)
