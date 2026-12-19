"""Appointment tools registered in the main repo: specs, policy, execution path, events."""

import json
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from agent_graphs.tools import build_tool_registry
from agent_graphs.tools.appointments import build_appointment_service
from appointments.models import TravelLeg
from appointments.seed_hamburg import seed_appointments
from appointments.slots import TZ
from appointments.tables import appointments_metadata
from appointments.tools import TOOL_BY_NAME, TOOL_DEFS, BookAppointmentArgs
from data_access.models import Base
from domain import UseCase
from event_contracts import EVENT_TOPICS, EventContext, InMemoryEventPublisher
from infra.seed.dataset import build_dataset, load_dataset
from model_gateway import ModelRole
from model_gateway.policy import POLICIES
from tool_contracts import ToolCallContext

pytestmark = pytest.mark.unit

TODAY = date(2026, 10, 30)  # a Friday
WRITE_TOOLS = {"book_appointment", "cancel_appointment", "save_profile_fact"}


# --- specs and policy ------------------------------------------------------------------


def test_specs_mirror_tool_defs():
    reg = build_tool_registry()
    for d in TOOL_DEFS:
        spec = reg.spec(d.name)
        assert spec.input_model is d.args_model
        assert spec.purpose == d.description
        assert spec.has_side_effect == (d.confirmation in {"booking", "cancellation", "fact"})
        assert spec.data_classification == "personal"
        assert spec.timeout_s == (30 if d.name == "calculate_travel_options" else 10)
        assert UseCase.APPOINTMENT_BOOKING in spec.use_cases
    assert all(reg.spec(n).idempotent for n in WRITE_TOOLS)
    assert UseCase.CARE_GUIDANCE in reg.spec("save_profile_fact").use_cases
    assert not reg.spec("calculate_travel_options").has_side_effect  # gated by policy


def test_no_tool_schema_takes_a_person_id():
    schemas = json.dumps(build_tool_registry().openai_tools(list(TOOL_BY_NAME)))
    assert "person" not in schemas.lower()


def test_policy_uses_private_role_only():
    policy = POLICIES[UseCase.APPOINTMENT_BOOKING]
    assert set(policy.roles.values()) == {ModelRole.PRIVATE_DATA}
    assert policy.cloud_fields == frozenset()
    assert policy.allowed_tools == frozenset(TOOL_BY_NAME)
    assert policy.confirmation_tools == {"calculate_travel_options", *WRITE_TOOLS}
    assert policy.max_runtime_s == 120


def test_care_may_save_profile_facts_with_confirmation():
    care = POLICIES[UseCase.CARE_GUIDANCE]
    assert "save_profile_fact" in care.allowed_tools
    assert "save_profile_fact" in care.confirmation_tools


def test_appointment_events_have_topics():
    types = {"intent.appointment.detected", "profile.context.loaded",
             "appointment.search.requested", "appointment.search.completed",
             "appointment.booked", "appointment.cancelled", "profile.fact.saved"}
    assert types <= set(EVENT_TOPICS)


# --- execution through the real registry -----------------------------------------------


class StubTravel:
    def __init__(self) -> None:
        self.calls = 0

    async def leg(self, origin, dest, mode, depart_at):
        self.calls += 1
        return TravelLeg(mode=mode, status="ok", duration_min=17)


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool,
                                 connect_args={"check_same_thread": False})
    tables = [t for t in appointments_metadata.sorted_tables if t.name != "person"]
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(lambda c: appointments_metadata.create_all(c, tables=tables))
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as s:
        await load_dataset(s, build_dataset())
        await seed_appointments(s, person_rows=False)
        await s.commit()
    yield sf
    await engine.dispose()


@pytest.fixture
def make_ctx(session_factory):
    travel, cache = StubTravel(), {}

    def make(person: str = "P101", key: str | None = None) -> ToolCallContext:
        return ToolCallContext(
            insured_person_id=person, conversation_id="conv-a",
            events=EventContext(correlation_id="c", conversation_id="conv-a",
                                insured_person_id=person),
            publisher=InMemoryEventPublisher(), session_factory=session_factory, today=TODAY,
            idempotency_key=key, extras={"travel": travel, "travel_cache": cache})

    make.travel = travel
    return make


async def _first_slot(ctx: ToolCallContext) -> dict:
    res = await build_tool_registry().execute(
        "search_appointments", {"practice_ids": ["PR-GP-01"]}, ctx)
    assert res.status == "success", res
    return res.facts["slots"][0]


async def test_datetime_result_serialises_through_registry(make_ctx):
    ctx = make_ctx()
    res = await build_tool_registry().execute(
        "search_appointments", {"practice_ids": ["PR-GP-01"]}, ctx)
    assert res.status == "success"
    start = res.facts["slots"][0]["start"]
    assert isinstance(start, str) and datetime.fromisoformat(start).date() >= TODAY
    json.loads(res.model_dump_json())  # what tool_agent sends back to the model


async def test_person_comes_from_context(make_ctx):
    res = await build_tool_registry().execute("get_profile_context", {}, make_ctx("P102"))
    assert res.status == "success"
    assert res.facts["facts"].get("preferred_time_of_day") == "morning"
    bad = await build_tool_registry().execute(
        "get_profile_context", {"person_id": "P101"}, make_ctx("P102"))
    assert bad.error_code == "invalid_arguments"


async def test_write_tools_need_idempotency_key(make_ctx):
    reg = build_tool_registry()
    slot = await _first_slot(make_ctx())
    res = await reg.execute("book_appointment", {"slot_id": slot["slot_id"]}, make_ctx())
    assert res.error_code == "confirmation_required"
    cancel = await reg.execute("cancel_appointment", {"booking_id": "BK-x"}, make_ctx())
    assert cancel.error_code == "confirmation_required"
    fact = await reg.execute("save_profile_fact", {"key": "has_car", "value": "false"},
                             make_ctx())
    assert fact.error_code == "confirmation_required"


async def test_book_is_idempotent_and_emits_id_only_event(make_ctx):
    reg = build_tool_registry()
    slot = await _first_slot(make_ctx())
    ctx = make_ctx(key="conf-1")
    first = await reg.execute("book_appointment", {"slot_id": slot["slot_id"]}, ctx)
    assert first.status == "success" and first.facts["status"] == "booked"
    assert isinstance(first.facts["when"], str)
    again = await reg.execute("book_appointment", {"slot_id": slot["slot_id"]},
                              make_ctx(key="conf-1"))
    assert again.facts["booking_id"] == first.facts["booking_id"]
    assert again.facts["status"] == "already_booked"
    booked = [e for e in ctx.publisher.events if e.event_type == "appointment.booked"]
    assert len(booked) == 1
    assert set(booked[0].payload) == {"person_id", "booking_id", "practice_id", "slot_id"}
    assert booked[0].tool_name == "book_appointment"
    assert booked[0].actor_type == "tool"


async def test_appointment_error_becomes_tool_error(make_ctx):
    res = await build_tool_registry().execute(
        "book_appointment", {"slot_id": "PR-GP-01-209901010900"}, make_ctx(key="k"))
    assert res.status == "error" and res.error_code == "slot_unknown"


async def test_save_fact_uses_context_references(make_ctx, session_factory):
    from sqlalchemy import select

    from appointments.tables import profile_fact, profile_fact_consent

    res = await build_tool_registry().execute(
        "save_profile_fact", {"key": "preferred_mode", "value": "bike"}, make_ctx(key="conf-f"))
    assert res.status == "success" and res.facts["status"] == "saved"
    async with session_factory() as s:
        row = (await s.execute(select(profile_fact, profile_fact_consent).join(
            profile_fact_consent, profile_fact_consent.c.fact_id == profile_fact.c.id).where(
            profile_fact.c.person_id == "P101",
            profile_fact.c.key == "preferred_mode"))).one()
    assert row.conversation_id == "conv-a" and row.confirmation_reference == "conf-f"


async def test_travel_cache_is_shared_across_calls(make_ctx):
    reg = build_tool_registry()
    slot = await _first_slot(make_ctx())
    res = await reg.execute("calculate_travel_options",
                            {"start": "home", "practice_ids": ["PR-GP-01"]}, make_ctx())
    assert res.status == "success" and make_ctx.travel.calls > 0
    # a fresh service (as in the confirmation step) still sees the travel time
    summary = await build_appointment_service(make_ctx()).booking_summary(
        "P101", BookAppointmentArgs(slot_id=slot["slot_id"], start="home", mode="transit"),
        "de")
    assert "17" in summary


async def test_travel_missing_is_unavailable(make_ctx):
    ctx = make_ctx()
    ctx.extras.pop("travel")
    res = await build_tool_registry().execute(
        "calculate_travel_options", {"start": "home", "practice_ids": ["PR-GP-01"]}, ctx)
    assert res.error_code == "travel_unavailable"


def test_clock_follows_context_day(make_ctx):
    svc = build_appointment_service(make_ctx())
    now = svc._clock()
    assert now.tzinfo is not None and now.astimezone(TZ).date() == TODAY
    assert abs(now - datetime.now(TZ).replace(year=TODAY.year, month=TODAY.month,
                                              day=TODAY.day)) < timedelta(minutes=1)
