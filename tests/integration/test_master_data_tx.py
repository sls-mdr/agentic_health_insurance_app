"""Master data, its history and the outbox events are one transaction (Story 7)."""

import asyncio
from dataclasses import replace
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from agent_graphs.tools.master_data import update_master_data_impl
from data_access import OutboxEventPublisher, make_engine, make_session_factory
from data_access.models import Address, AuditOutbox, InsuredPerson, MasterDataHistory
from event_contracts import EventEnvelope, InMemoryEventPublisher
from tests.integration.conftest import _db_url
from tests.support.kafka import DemoCheckContext
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.master_data import UpdateMasterDataInput

pytestmark = pytest.mark.integration

OLD = {"street": "Lindenstraße 4", "postal_code": "10115", "city": "Berlin"}
NEW = {"street": "Rosenweg 8", "postal_code": "04109", "city": "Leipzig"}
NEWER = NEW | {"street": "Rosenweg 10"}


@pytest.fixture
async def md_ctx():
    person = f"TEST-{uuid4().hex[:8]}"
    engine = make_engine(_db_url())
    factory = make_session_factory(engine)
    async with factory() as s:
        s.add(InsuredPerson(id=person, first_name="Test", last_name="Person",
                            birth_date=date(1990, 1, 1), insurance_number=uuid4().hex[:10],
                            scenario="test"))
        await s.flush()
        s.add(Address(id=f"{person}-home", person_id=person, kind="home", region="Berlin",
                      valid_from=date(2015, 1, 1), **OLD))
        await s.commit()
    yield ToolCallContext(
        insured_person_id=person, conversation_id=person,
        events=DemoCheckContext(correlation_id=person, conversation_id=person,
                                insured_person_id=person),
        publisher=OutboxEventPublisher(factory), session_factory=factory,
        today=date(2026, 12, 1))
    async with factory() as s:
        await s.execute(delete(AuditOutbox).where(
            AuditOutbox.envelope["conversation_id"].as_string() == person))
        for model in (MasterDataHistory, Address):
            await s.execute(delete(model).where(model.person_id == person))
        await s.execute(delete(InsuredPerson).where(InsuredPerson.id == person))
        await s.commit()
    await engine.dispose()


async def update(ctx, key: str, proposed=NEW, expected=OLD):
    return await update_master_data_impl(
        UpdateMasterDataInput(field="address", proposed=proposed, expected=expected),
        replace(ctx, idempotency_key=f"{ctx.insured_person_id}-{key}"))


async def select_all(ctx, stmt):
    async with ctx.session_factory() as s:
        return list(await s.scalars(stmt))


async def home_addresses(ctx):
    return await select_all(ctx, select(Address).where(
        Address.person_id == ctx.insured_person_id).order_by(Address.valid_to.nulls_last()))


async def current_address(ctx) -> dict[str, str]:
    [row] = [a for a in await home_addresses(ctx) if a.valid_to is None]
    return {"street": row.street, "postal_code": row.postal_code, "city": row.city}


async def history(ctx):
    return await select_all(ctx, select(MasterDataHistory).where(
        MasterDataHistory.person_id == ctx.insured_person_id))


async def outbox_events(ctx) -> list[EventEnvelope]:
    rows = await select_all(ctx, select(AuditOutbox).where(
        AuditOutbox.envelope["conversation_id"].as_string() == ctx.conversation_id)
        .order_by(AuditOutbox.id))
    return [EventEnvelope.model_validate(r.envelope) for r in rows]


async def test_change_history_and_outbox_are_saved_together(md_ctx):
    out = await update(md_ctx, "1")
    assert (out.status, out.before, out.after) == ("changed", OLD, NEW)
    old, new = await home_addresses(md_ctx)
    assert old.valid_to == new.valid_from == md_ctx.today
    assert (new.valid_to, new.region) == (None, "Sachsen")
    [h] = await history(md_ctx)
    assert (h.id, h.old_value, h.new_value) == (out.change_id, OLD, NEW)
    requested, changed = await outbox_events(md_ctx)
    assert (requested.event_type, changed.event_type) == \
        ("master_data.change.requested", "master_data.changed")
    assert changed.causation_id == requested.event_id
    assert changed.payload == {"change_id": out.change_id, "field": "address",
                               "changed_parts": ["city", "postal_code", "street"]}
    assert not any(v in changed.summary for v in [*OLD.values(), *NEW.values()])


async def test_outbox_failure_leaves_master_data_unchanged(md_ctx):
    md_ctx.publisher = InMemoryEventPublisher()
    md_ctx.publisher.fail = True
    with pytest.raises(ToolError) as exc:
        await update(md_ctx, "2")
    assert exc.value.code == "audit_unavailable"
    assert await current_address(md_ctx) == OLD and await history(md_ctx) == []


async def test_replay_changes_once(md_ctx):
    first, second = await update(md_ctx, "3"), await update(md_ctx, "3")
    assert second.status == "already_changed" and second.change_id == first.change_id
    assert second.after == NEW and len(await history(md_ctx)) == 1


async def test_value_changed_since_preview_is_not_overwritten(md_ctx):
    await update(md_ctx, "4")
    with pytest.raises(ToolError) as exc:
        await update(md_ctx, "5", proposed=NEWER)  # still expects OLD
    assert exc.value.code == "stale_value" and await current_address(md_ctx) == NEW
    assert len(await history(md_ctx)) == 1


async def test_two_confirmations_at_once_change_only_once(md_ctx):
    results = await asyncio.gather(update(md_ctx, "6"), update(md_ctx, "7", proposed=NEWER),
                                   return_exceptions=True)
    assert [r.code for r in results if isinstance(r, ToolError)] == ["stale_value"]
    assert len(await history(md_ctx)) == 1


async def test_second_change_on_the_same_day_keeps_one_current_address(md_ctx):
    await update(md_ctx, "8")
    await update(md_ctx, "9", proposed=NEWER, expected=NEW)
    assert await current_address(md_ctx) == NEWER and len(await history(md_ctx)) == 2


async def test_invalid_change_is_rejected_again_when_saving(md_ctx):
    with pytest.raises(ToolError) as exc:
        await update(md_ctx, "10", proposed=NEW | {"postal_code": "99999"})
    assert exc.value.code == "invalid_change" and await current_address(md_ctx) == OLD
