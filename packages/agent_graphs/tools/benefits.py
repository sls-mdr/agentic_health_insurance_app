from sqlalchemy.exc import OperationalError

from data_access import BenefitRepository
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.benefits import BenefitHistoryInput, BenefitHistoryOutput


async def get_benefit_history_impl(args: BenefitHistoryInput,
                                   ctx: ToolCallContext) -> BenefitHistoryOutput:
    try:
        async with ctx.session_factory() as session:
            items = await BenefitRepository(session).get_history(
                ctx.insured_person_id, args.start_date, args.end_date)
    except OperationalError as exc:
        raise ToolError("db_unavailable") from exc
    return BenefitHistoryOutput(period_start=args.start_date, period_end=args.end_date,
                                count=len(items), items=items)
