"""The one way a confirmed tool writes (Spec 6.5, 6.6).

One transaction holds the idempotency check, the domain change and its outbox events. A repeat
with the same key changes nothing, returns the stored result and is logged as an event.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from event_contracts import EventPublishError, emit
from tool_contracts import ToolCallContext, ToolError


@dataclass(frozen=True)
class WriteEvent:
    event_type: str
    payload: dict
    data_classification: str


async def confirmed_write[T](
    ctx: ToolCallContext,
    tool_name: str,
    find_existing: Callable[[AsyncSession, str], Awaitable[T | None]],
    write: Callable[[AsyncSession, str], Awaitable[tuple[T, list[WriteEvent]]]],
) -> T:
    key = ctx.idempotency_key
    if not key:
        raise ToolError("confirmation_required")
    before = ctx.events.last_event_id
    try:
        async with ctx.session_factory() as s, s.begin():
            if s.get_bind().dialect.name == "postgresql":  # one execution per key at a time
                await s.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))
            result = await find_existing(s, key)
            replayed = result is not None
            if not replayed:
                result, events = await write(s, key)
                for e in events:
                    await emit(ctx.events, ctx.publisher.within(s), e.event_type, e.payload,
                               actor_type="tool", data_classification=e.data_classification,
                               required=True, tool_name=tool_name, idempotency_key=key,
                               confirmation_reference=key)
    except BaseException as exc:  # includes cancellation by the tool timeout
        # rolled-back events never existed, so nothing may point to them as its cause
        ctx.events.last_event_id = before
        if isinstance(exc, EventPublishError):
            raise ToolError("audit_unavailable") from exc
        if isinstance(exc, SQLAlchemyError):
            raise ToolError("write_failed") from exc
        raise
    if replayed:
        await emit(ctx.events, ctx.publisher, "tool.execution.replayed", {},
                   actor_type="tool", data_classification="internal", tool_name=tool_name,
                   idempotency_key=key)
    return result
