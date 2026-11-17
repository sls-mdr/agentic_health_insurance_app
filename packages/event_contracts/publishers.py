import asyncio
from typing import Protocol

from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError

from .envelope import EventEnvelope
from .topics import topic_for

SEND_TIMEOUT_S = 5.0


HEADER_FIELDS = ("event_type", "use_case", "actor_type", "data_classification")


def kafka_headers(event: EventEnvelope) -> list[tuple[str, bytes]]:
    """Kafka headers for filtering in Kafbat UI; empty values are left out."""
    return [(f, str(getattr(event, f)).encode()) for f in HEADER_FIELDS if getattr(event, f)]


class EventPublishError(Exception):
    """Raised when an event could not be published."""


class EventPublisher(Protocol):
    async def publish(self, event: EventEnvelope) -> None: ...


class KafkaEventPublisher:
    def __init__(self, bootstrap: str) -> None:
        self._bootstrap = bootstrap
        self._producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        self._producer = AIOKafkaProducer(bootstrap_servers=self._bootstrap)
        await self._producer.start()

    async def stop(self) -> None:
        if self._producer is not None:
            await self._producer.stop()
            self._producer = None

    async def publish(self, event: EventEnvelope) -> None:
        if self._producer is None:
            raise EventPublishError("publisher not started")
        try:
            await asyncio.wait_for(
                self._producer.send_and_wait(
                    topic_for(event.event_type).value,
                    value=event.model_dump_json().encode(),
                    key=event.conversation_id.encode(),
                    headers=kafka_headers(event),
                ),
                timeout=SEND_TIMEOUT_S,
            )
        except (KafkaError, TimeoutError) as exc:
            raise EventPublishError(f"{type(exc).__name__}: {exc}") from exc


class InMemoryEventPublisher:
    def __init__(self) -> None:
        self.events: list[EventEnvelope] = []
        self.fail = False

    async def publish(self, event: EventEnvelope) -> None:
        if self.fail:
            raise EventPublishError("simulated publish failure")
        self.events.append(event)
