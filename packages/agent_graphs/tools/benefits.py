from dateutil.relativedelta import relativedelta
from sqlalchemy.exc import OperationalError

from data_access import BenefitRepository
from domain.benefits import group_benefits
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.benefits import BenefitHistoryInput, BenefitHistoryOutput

MAX_YEARS_BACK = 10


async def get_benefit_history_impl(args: BenefitHistoryInput,
                                   ctx: ToolCallContext) -> BenefitHistoryOutput:
    """Benefits of the session's person only; the person id never comes from the model."""
    if args.start_date and args.start_date < ctx.today - relativedelta(years=MAX_YEARS_BACK):
        raise ToolError("period_too_long")
    end, clipped = args.end_date, False
    if end and end > ctx.today:
        end, clipped = ctx.today, True
    try:
        async with ctx.session_factory() as session:
            items = await BenefitRepository(session).get_history(ctx.insured_person_id,
                                                                 args.start_date, end)
    except OperationalError as exc:
        raise ToolError("db_unavailable") from exc
    overview = group_benefits(items, args.start_date, end)
    return BenefitHistoryOutput(**overview.model_dump(), end_clipped=clipped)
