"""Bindings of the appointment tools: AppointmentService per call, person from the context.

The service is rebuilt for every tool call. Travel provider and travel cache come from
`ctx.extras` (one instance per process, see GraphDeps) so the booking summary still
finds the travel time computed in an earlier turn.
"""

from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from appointments.models import AppointmentError, TravelLeg
from appointments.service import AppointmentService
from appointments.slots import TZ
from appointments.store_sql import SqlAppointmentStore, SqlMemoryStore
from appointments.tools import (
    BookAppointmentArgs,
    CalculateTravelArgs,
    CancelAppointmentArgs,
    GetProfileContextArgs,
    SaveProfileFactArgs,
    SearchAppointmentsArgs,
    SearchPracticesArgs,
)
from data_access.person_directory import MainPersonDirectory
from event_contracts import emit
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.appointments import AppointmentToolOutput


class _NoTravel:
    """Stands in when no travel provider is wired: every mode is unavailable, no estimate."""

    async def leg(self, origin, dest, mode, depart_at) -> TravelLeg:
        return TravelLeg(mode=mode, status="unavailable")


def _clock(ctx: ToolCallContext) -> Callable[[], datetime]:
    """Now on the turn's day (Europe/Berlin), so slots follow the conversation's today."""
    return lambda: datetime.combine(ctx.today, datetime.now(TZ).time(), TZ)


def build_appointment_service(ctx: ToolCallContext, tool_name: str | None = None, *,
                              emit_events: bool = True) -> AppointmentService:
    """emit_events=False for the graph's own lookups (language, consent, summaries):
    only tool calls produce audit events."""

    async def on_event(event_type: str, payload: dict) -> None:
        await emit(ctx.events, ctx.publisher, event_type, payload, actor_type="tool",
                   data_classification="internal", tool_name=tool_name)

    sf = ctx.session_factory
    return AppointmentService(
        SqlAppointmentStore(sf), SqlMemoryStore(sf),
        ctx.extras.get("travel") or _NoTravel(), MainPersonDirectory(sf),
        on_event=on_event if emit_events else None, clock=_clock(ctx),
        travel_cache=ctx.extras.setdefault("travel_cache", {}))


def _confirmed_key(ctx: ToolCallContext) -> str:
    """Write tools run only after a confirmation; its id is the idempotency key."""
    if not ctx.idempotency_key:
        raise ToolError("confirmation_required")
    return ctx.idempotency_key


async def _run(ctx: ToolCallContext, tool_name: str,
               call: Callable[[AppointmentService, str], Awaitable[dict[str, Any]]]
               ) -> AppointmentToolOutput:
    service = build_appointment_service(ctx, tool_name)
    try:
        result = await call(service, ctx.insured_person_id)
    except AppointmentError as exc:
        raise ToolError(exc.code) from exc
    except LookupError as exc:  # the service's "unknown person"
        raise ToolError("unknown_person") from exc
    return AppointmentToolOutput(**result)


async def get_profile_context_impl(args: GetProfileContextArgs,
                                   ctx: ToolCallContext) -> BaseModel:
    return await _run(ctx, "get_profile_context", lambda s, pid: s.profile_context(pid))


async def search_practices_impl(args: SearchPracticesArgs, ctx: ToolCallContext) -> BaseModel:
    return await _run(ctx, "search_practices", lambda s, pid: s.search_practices(pid, args))


async def calculate_travel_options_impl(args: CalculateTravelArgs,
                                        ctx: ToolCallContext) -> BaseModel:
    return await _run(ctx, "calculate_travel_options",
                      lambda s, pid: s.travel_options(pid, args))


async def search_appointments_impl(args: SearchAppointmentsArgs,
                                   ctx: ToolCallContext) -> BaseModel:
    return await _run(ctx, "search_appointments",
                      lambda s, pid: s.search_appointments(pid, args))


async def book_appointment_impl(args: BookAppointmentArgs, ctx: ToolCallContext) -> BaseModel:
    key = _confirmed_key(ctx)
    return await _run(ctx, "book_appointment", lambda s, pid: s.book(pid, args, key))


async def cancel_appointment_impl(args: CancelAppointmentArgs,
                                  ctx: ToolCallContext) -> BaseModel:
    _confirmed_key(ctx)
    return await _run(ctx, "cancel_appointment", lambda s, pid: s.cancel(pid, args))


async def save_profile_fact_impl(args: SaveProfileFactArgs, ctx: ToolCallContext) -> BaseModel:
    key = _confirmed_key(ctx)
    # like confirmed_write: the confirmation id is both idempotency key and reference
    return await _run(ctx, "save_profile_fact", lambda s, pid: s.save_fact(
        pid, args, conversation_id=ctx.conversation_id, confirmation_reference=key,
        idempotency_key=key))


APPOINTMENT_IMPLS = {
    "get_profile_context": get_profile_context_impl,
    "search_practices": search_practices_impl,
    "calculate_travel_options": calculate_travel_options_impl,
    "search_appointments": search_appointments_impl,
    "book_appointment": book_appointment_impl,
    "cancel_appointment": cancel_appointment_impl,
    "save_profile_fact": save_profile_fact_impl,
}
