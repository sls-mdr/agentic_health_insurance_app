import asyncio
from typing import Any, Protocol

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


class TransactionalEventPublisher(EventPublisher, Protocol):
    """A publisher that can also take part in the caller's database transaction."""

    def within(self, session: Any) -> EventPublisher: ...


class KafkaEventPublisher:
    """Sends to Kafka. With send_timeout_s=None only Kafka's own request timeout applies."""

    def __init__(self, bootstrap: str, send_timeout_s: float | None = SEND_TIMEOUT_S) -> None:
        self._bootstrap = bootstrap
        self._send_timeout_s = send_timeout_s
        self._producer: AIOKafkaProducer | None = None

    async def start(self) -> None:
        self._producer = AIOKafkaProducer(bootstrap_servers=self._bootstrap, acks="all")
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
                timeout=self._send_timeout_s,
            )
        except (KafkaError, TimeoutError) as exc:
            raise EventPublishError(f"{type(exc).__name__}: {exc}") from exc


class InMemoryEventPublisher:
    def __init__(self) -> None:
        self.events: list[EventEnvelope] = []
        self.fail = False

    def within(self, session: Any) -> EventPublisher:
        return self

    async def publish(self, event: EventEnvelope) -> None:
        if self.fail:
            raise EventPublishError("simulated publish failure")
        self.events.append(event)
