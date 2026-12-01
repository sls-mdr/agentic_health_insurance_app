from datetime import date

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from agent_graphs.confirmation import result_text
from agent_graphs.tools.confirmed_write import WriteEvent, confirmed_write
from data_access.models import Case
from domain.texts import t
from event_contracts import EventContext, InMemoryEventPublisher
from tool_contracts import ToolCallContext, ToolError, ToolResult

pytestmark = pytest.mark.unit


@pytest.fixture
def ctx(factory):
    events = EventContext(correlation_id="c", conversation_id="conv", insured_person_id="P001",
                          last_event_id="before")
    return ToolCallContext(insured_person_id="P001", conversation_id="conv", events=events,
                           publisher=InMemoryEventPublisher(), session_factory=factory,
                           today=date(2026, 12, 1), idempotency_key="k1")


async def find_case(session, key):
    return await session.scalar(select(Case.id).where(Case.idempotency_key == key))


async def write_case(session, key):
    session.add(Case(id="CASE-1", person_id="P001", kind="demo", status="draft",
                     idempotency_key=key))
    await session.flush()
    return "CASE-1", [WriteEvent("document.saved", {"case_id": "CASE-1"}, "internal")]


async def count_cases(ctx) -> int:
    async with ctx.session_factory() as s:
        return await s.scalar(select(func.count()).select_from(Case))


async def test_replay_returns_existing_and_is_logged(ctx):
    a = await confirmed_write(ctx, "demo", find_case, write_case)
    b = await confirmed_write(ctx, "demo", find_case, write_case)
    assert a == b and await count_cases(ctx) == 1
    assert [e.event_type for e in ctx.publisher.events] == \
        ["document.saved", "tool.execution.replayed"]
    assert {e.idempotency_key for e in ctx.publisher.events} == {"k1"}


async def test_failed_audit_rolls_back_and_restores_causation(ctx):
    ctx.publisher.fail = True
    with pytest.raises(ToolError) as exc:
        await confirmed_write(ctx, "demo", find_case, write_case)
    assert exc.value.code == "audit_unavailable" and await count_cases(ctx) == 0
    assert ctx.events.last_event_id == "before"


async def test_database_error_is_reported_as_failed_write(ctx):
    async def broken(session, key):
        raise OperationalError("insert", {}, Exception("down"))

    with pytest.raises(ToolError) as exc:
        await confirmed_write(ctx, "demo", find_case, broken)
    assert exc.value.code == "write_failed"


async def test_without_confirmation_nothing_is_written(ctx):
    ctx.idempotency_key = None
    with pytest.raises(ToolError) as exc:
        await confirmed_write(ctx, "demo", find_case, write_case)
    assert exc.value.code == "confirmation_required" and await count_cases(ctx) == 0


@pytest.mark.parametrize("code", ["audit_unavailable", "write_failed"])
def test_failed_write_never_claims_success(code):
    result = ToolResult(tool_name="request_callback", status="error", error_code=code)
    assert result_text(result) == t("errors.write_failed")
