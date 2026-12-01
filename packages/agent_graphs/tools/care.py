from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from agent_graphs.tools.confirmed_write import WriteEvent, confirmed_write
from data_access import CallbackRepository, ContactPointRepository, ProfileRepository
from data_access.models import CallbackRequest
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
    """Callback row and callback.requested are saved together or not at all."""

    async def find(s: AsyncSession, key: str) -> CallbackOutput | None:
        row = await CallbackRepository(s).find_by_key(key)
        if row is None:
            return None
        point = await ContactPointRepository(s).get(row.contact_point_id)
        return CallbackOutput(callback_id=row.id, status="already_requested",
                              contact_point_name=point.name if point else "",
                              phone_masked=mask_phone(row.phone))

    async def write(s: AsyncSession, key: str) -> tuple[CallbackOutput, list[WriteEvent]]:
        point = await ContactPointRepository(s).get(args.contact_point_id)
        profile = await ProfileRepository(s).get(ctx.insured_person_id)
        if point is None or profile is None or point.region != profile.region:
            raise ToolError("unknown_contact_point")
        row = CallbackRequest(id=f"CB-{uuid4().hex[:10]}", person_id=profile.id,
                              contact_point_id=point.id, topic=args.topic,
                              phone=profile.phone, preferred_time=args.preferred_time,
                              status="requested", idempotency_key=key)
        await CallbackRepository(s).add(row)
        output = CallbackOutput(callback_id=row.id, status="requested",
                                contact_point_name=point.name,
                                phone_masked=mask_phone(row.phone))
        return output, [WriteEvent("callback.requested", {
            "callback_id": row.id, "contact_point_id": point.id,
            "preferred_time": args.preferred_time}, "personal")]

    return await confirmed_write(ctx, "request_callback", find, write)
