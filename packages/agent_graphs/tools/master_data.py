"""Master-data tools (Story 7). Events carry the change_id and field names, never values."""

from sqlalchemy.ext.asyncio import AsyncSession

from agent_graphs.tools.confirmed_write import WriteEvent, confirmed_write
from data_access import MasterDataRepository
from data_access.models import MasterDataHistory
from domain.master_data import ChangeCheck, MasterDataField, check_change
from event_contracts import emit
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.master_data import (
    GetInsuredProfileInput,
    MasterDataChanged,
    MasterDataView,
    UpdateMasterDataInput,
    ValidateMasterDataInput,
)

Values = dict[MasterDataField, dict[str, str]]


async def _current(session: AsyncSession, ctx: ToolCallContext, *, lock: bool = False) -> Values:
    values = await MasterDataRepository(session).current(ctx.insured_person_id, lock=lock)
    if values is None:
        raise ToolError("unknown_person")
    return values


async def get_insured_profile_impl(args: GetInsuredProfileInput,
                                   ctx: ToolCallContext) -> MasterDataView:
    async with ctx.session_factory() as s:
        values = await _current(s, ctx)
    await emit(ctx.events, ctx.publisher, "master_data.current.loaded", {}, actor_type="tool",
               data_classification="internal", tool_name="get_insured_profile")
    return MasterDataView(values=values)


async def validate_master_data_change_impl(args: ValidateMasterDataInput,
                                           ctx: ToolCallContext) -> ChangeCheck:
    async with ctx.session_factory() as s:
        values = await _current(s, ctx)
    check = check_change(args.field, args.proposed, values[args.field])
    await emit(ctx.events, ctx.publisher, "master_data.validation.completed",
               {"field": check.field.value, "status": check.status, "code": check.code},
               actor_type="tool", data_classification="internal",
               tool_name="validate_master_data_change")
    return check


async def update_master_data_impl(args: UpdateMasterDataInput,
                                  ctx: ToolCallContext) -> MasterDataChanged:
    """Change, history entry and both domain events are saved together or not at all."""

    def output(row: MasterDataHistory, status: str) -> MasterDataChanged:
        return MasterDataChanged(change_id=row.id, field=row.field, status=status,
                                 before=row.old_value, after=row.new_value)

    async def find(s: AsyncSession, key: str) -> MasterDataChanged | None:
        row = await MasterDataRepository(s).find_by_key(ctx.insured_person_id, key)
        return output(row, "already_changed") if row else None

    async def write(s: AsyncSession, key: str) -> tuple[MasterDataChanged, list[WriteEvent]]:
        current = (await _current(s, ctx, lock=True))[args.field]
        if current != args.expected:
            raise ToolError("stale_value")
        check = check_change(args.field, args.proposed, current)
        if check.status != "valid":
            raise ToolError("invalid_change")
        row = await MasterDataRepository(s).apply(ctx.insured_person_id, check, ctx.today, key)
        parts = sorted(k for k, v in check.after.items() if check.before.get(k) != v)
        return output(row, "changed"), [
            WriteEvent("master_data.change.requested", {"field": row.field}, "internal"),
            WriteEvent("master_data.changed", {"change_id": row.id, "field": row.field,
                                               "changed_parts": parts}, "personal")]

    return await confirmed_write(ctx, "update_master_data", find, write)
