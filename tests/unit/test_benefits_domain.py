import contextlib
from datetime import date
from decimal import Decimal

import pytest

from agent_graphs.tools.benefits import get_benefit_history_impl as benefit_impl
from domain import BenefitItem
from domain.benefits import group_benefits
from event_contracts import EventContext, InMemoryEventPublisher
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.benefits import BenefitHistoryInput

pytestmark = pytest.mark.unit


def bi(day: str, category: str, amount: str) -> BenefitItem:
    return BenefitItem(date=date.fromisoformat(day), category=category, description="d",
                       provider_name="p", amount_eur=Decimal(amount), icd10_codes=["J06.9"],
                       diagnosis_labels=["Infekt"])


def test_grouping_totals():
    items = [bi("2025-02-01", "Arznei", "12.50"), bi("2025-03-01", "Arznei", "7.50"),
             bi("2025-04-01", "Krankenhaus", "900.00")]
    o = group_benefits(items, date(2025, 1, 1), date(2025, 12, 31))
    assert [g.category for g in o.groups] == ["Krankenhaus", "Arznei"]
    assert o.total_eur == Decimal("920.00") and o.count == 3
    assert o.table[0]["Betrag"] == "12,50" and o.table[0]["Datum"] == "01.02.2025"
    assert o.table[0]["Diagnosen"] == "Infekt (J06.9)"


def test_thousands_use_german_format():
    o = group_benefits([bi("2025-01-01", "K", "1234.5")], None, None)
    assert o.table[0]["Betrag"] == "1.234,50"


class FakeRepo:
    def __init__(self, session) -> None:
        pass

    async def get_history(self, person_id, start, end):
        return []


@pytest.fixture
def tool_ctx_today_2026_10_30(monkeypatch):
    monkeypatch.setattr("agent_graphs.tools.benefits.BenefitRepository", FakeRepo)

    @contextlib.asynccontextmanager
    async def session_factory():
        yield object()

    return ToolCallContext(insured_person_id="P001", conversation_id="c",
                           events=EventContext(correlation_id="c", conversation_id="c",
                                               insured_person_id="P001"),
                           publisher=InMemoryEventPublisher(), session_factory=session_factory,
                           today=date(2026, 10, 30))


async def test_future_end_is_clipped(tool_ctx_today_2026_10_30):
    out = await benefit_impl(BenefitHistoryInput(start_date=date(2026, 1, 1),
                                                 end_date=date(2026, 12, 31)),
                             tool_ctx_today_2026_10_30)
    assert out.period_end == date(2026, 10, 30) and out.end_clipped


async def test_too_long_period_rejected(tool_ctx_today_2026_10_30):
    with pytest.raises(ToolError, match="period_too_long"):
        await benefit_impl(BenefitHistoryInput(start_date=date(2010, 1, 1), end_date=None),
                           tool_ctx_today_2026_10_30)
