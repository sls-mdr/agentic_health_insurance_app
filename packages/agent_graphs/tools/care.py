from uuid import uuid4

from data_access import CallbackRepository, ContactPointRepository, ProfileRepository
from data_access.models import CallbackRequest
from event_contracts import EventPublishError, emit
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.care import (
    CallbackOutput,
    ContactPointOutput,
    ContactPointView,
    FindContactPointInput,
    RequestCallbackInput,
)

_KIND = {"pflegeberatung": "beratungsstelle", "pflegestuetzpunkt": "pflegestuetzpunkt"}


def mask_phone(phone: str) -> str:
    digits = [i for i, ch in enumerate(phone) if ch.isdigit()]
    keep = set(digits[-3:])
    return "".join(ch if (not ch.isdigit() or i in keep or i < 4) else "*"
                   for i, ch in enumerate(phone))


async def _region(session, person_id: str) -> str:
    profile = await ProfileRepository(session).get(person_id)
    if profile is None:
        raise ToolError("unknown_person")
    return profile.region


async def find_contact_point_impl(args: FindContactPointInput,
                                  ctx: ToolCallContext) -> ContactPointOutput:
    async with ctx.session_factory() as s:
        region = await _region(s, ctx.insured_person_id)
        rows = await ContactPointRepository(s).for_region(region)
    preferred = _KIND[args.topic]
    rows.sort(key=lambda r: r.kind != preferred)  # preferred kind first
    return ContactPointOutput(region=region, points=[
        ContactPointView(id=r.id, name=r.name, kind=r.kind, phone=r.phone, url=r.url)
        for r in rows])


async def request_callback_impl(args: RequestCallbackInput,
                                ctx: ToolCallContext) -> CallbackOutput:
    """One transaction: idempotency check, region check, insert, audit event, commit.
    The audit event is published before the commit (Spec 6.5, Phase-1 variant); if it
    cannot be published, the transaction rolls back."""
    key = ctx.idempotency_key or uuid4().hex
    async with ctx.session_factory() as s:
        async with s.begin():
            callbacks = CallbackRepository(s)
            existing = await callbacks.find_by_key(key)
            if existing is not None:
                point = await ContactPointRepository(s).get(existing.contact_point_id)
                return CallbackOutput(callback_id=existing.id, status="already_requested",
                                      contact_point_name=point.name if point else "",
                                      phone_masked=mask_phone(existing.phone))
            point = await ContactPointRepository(s).get(args.contact_point_id)
            profile = await ProfileRepository(s).get(ctx.insured_person_id)
            if point is None or profile is None or point.region != profile.region:
                raise ToolError("unknown_contact_point")
            row = CallbackRequest(id=f"CB-{uuid4().hex[:10]}", person_id=profile.id,
                                  contact_point_id=point.id, topic=args.topic,
                                  phone=profile.phone, preferred_time=args.preferred_time,
                                  status="requested", idempotency_key=key)
            await callbacks.add(row)
            try:
                await emit(ctx.events, ctx.publisher, "callback.requested",
                           {"callback_id": row.id, "contact_point_id": point.id,
                            "preferred_time": args.preferred_time},
                           actor_type="tool", data_classification="personal", required=True,
                           tool_name="request_callback", idempotency_key=key,
                           confirmation_reference=ctx.idempotency_key)
            except EventPublishError as exc:
                raise ToolError("audit_unavailable") from exc  # rolls the transaction back
    return CallbackOutput(callback_id=row.id, status="requested", contact_point_name=point.name,
                          phone_masked=mask_phone(row.phone))
