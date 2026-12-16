"""Transactional outbox (Spec 6.5): events are rows first, the outbox-worker sends them.

Delivery to Kafka is at-least-once; consumers recognise duplicates by event_id.
"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from data_access.models import AuditOutbox
from event_contracts import EventEnvelope, EventPublisher, EventPublishError, topic_for


async def _add(session: AsyncSession, event: EventEnvelope) -> None:
    try:
        topic_for(event.event_type)  # an event without a topic would block the worker
        session.add(AuditOutbox(event_id=event.event_id, event_type=event.event_type,
                                envelope=event.model_dump(mode="json")))
        await session.flush()
    except (KeyError, SQLAlchemyError) as exc:
        raise EventPublishError(f"outbox: {type(exc).__name__}") from exc


class _SessionOutbox:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def publish(self, event: EventEnvelope) -> None:
        await _add(self._session, event)


class OutboxEventPublisher:
    """publish() commits on its own; within(session) joins the caller's transaction."""

    def __init__(self, session_factory: Any) -> None:
        self._session_factory = session_factory

    async def publish(self, event: EventEnvelope) -> None:
        try:
            async with self._session_factory() as session, session.begin():
                await _add(session, event)
        except SQLAlchemyError as exc:  # connection or commit failed
            raise EventPublishError(f"outbox: {type(exc).__name__}") from exc

    def within(self, session: AsyncSession) -> EventPublisher:
        return _SessionOutbox(session)


class OutboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def next_pending(self) -> AuditOutbox | None:
        """Oldest unpublished event, locked. No SKIP LOCKED: that would break the order."""
        return await self._s.scalar(
            select(AuditOutbox).where(AuditOutbox.published_at.is_(None))
            .order_by(AuditOutbox.id).limit(1).with_for_update())

    async def pending_count(self) -> int:
        return await self._s.scalar(select(func.count()).select_from(AuditOutbox).where(
            AuditOutbox.published_at.is_(None))) or 0
