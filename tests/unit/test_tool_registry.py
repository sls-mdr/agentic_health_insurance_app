import asyncio
import contextlib
import json
from datetime import date
from decimal import Decimal

import pytest
from pydantic import BaseModel

from agent_graphs.tools import build_tool_registry
from domain import BenefitItem, UseCase
from event_contracts import EventContext, InMemoryEventPublisher
from tool_contracts import ToolCallContext, ToolRegistry, ToolSpec

pytestmark = pytest.mark.unit


class FakeBenefitRepository:
    called_with_person: str | None = None

    def __init__(self, session) -> None:
        pass

    async def get_history(self, person_id, start, end):
        FakeBenefitRepository.called_with_person = person_id
        return [BenefitItem(date=date(2025, 3, 1), category="Arztbesuch", description="x",
                            provider_name="Praxis", amount_eur=Decimal("10.00"),
                            icd10_codes=[], diagnosis_labels=[])]


@pytest.fixture
def fake_benefits(monkeypatch):
    FakeBenefitRepository.called_with_person = None
    monkeypatch.setattr("agent_graphs.tools.benefits.BenefitRepository", FakeBenefitRepository)
    return FakeBenefitRepository


@pytest.fixture
def tool_ctx(fake_benefits) -> ToolCallContext:
    @contextlib.asynccontextmanager
    async def session_factory():
        yield object()

    return ToolCallContext(
        insured_person_id="P001", conversation_id="conv",
        events=EventContext(correlation_id="c", conversation_id="conv",
                            insured_person_id="P001"),
        publisher=InMemoryEventPublisher(), session_factory=session_factory,
        today=date(2026, 10, 30),
    )


class Empty(BaseModel):
    pass


def slow_spec(timeout_s: float) -> ToolSpec:
    return ToolSpec(name="slow", purpose="sleeps", input_model=Empty, output_model=Empty,
                    use_cases=frozenset({UseCase.BENEFIT_HISTORY}), data_classification="internal",
                    has_side_effect=False, timeout_s=timeout_s, error_codes=frozenset({"timeout"}),
                    idempotent=True)


async def slow_impl(args, ctx):
    await asyncio.sleep(1)
    return Empty()


async def test_invalid_args_become_error_result(tool_ctx):
    res = await build_tool_registry().execute(
        "get_benefit_history", {"start_date": "2025-12-31", "end_date": "2025-01-01"}, tool_ctx)
    assert res.status == "error" and res.error_code == "invalid_arguments"


async def test_timeout_becomes_error_result(tool_ctx):
    reg = ToolRegistry()
    reg.register(slow_spec(timeout_s=0.01), slow_impl)
    assert (await reg.execute("slow", {}, tool_ctx)).error_code == "timeout"


async def test_person_id_comes_from_context_not_args(tool_ctx, fake_benefits):
    res = await build_tool_registry().execute(
        "get_benefit_history", {"insured_person_id": "P002"}, tool_ctx)
    assert res.status == "success"
    assert fake_benefits.called_with_person == tool_ctx.insured_person_id == "P001"


async def test_execute_emits_requested_and_completed(tool_ctx):
    await build_tool_registry().execute("get_benefit_history", {}, tool_ctx)
    types = [e.event_type for e in tool_ctx.publisher.events]
    assert types == ["tool.execution.requested", "tool.execution.completed"]
    assert all(e.tool_name == "get_benefit_history" for e in tool_ctx.publisher.events)


async def test_success_result_carries_facts_and_table_display(tool_ctx):
    res = await build_tool_registry().execute("get_benefit_history", {}, tool_ctx)
    assert res.display == "table" and res.facts["count"] == 1


def test_openai_tool_schema_has_no_person_id():
    schema = build_tool_registry().openai_tools(["get_benefit_history"])[0]
    assert schema["function"]["name"] == "get_benefit_history"
    assert "insured_person_id" not in json.dumps(schema)
