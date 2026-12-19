"""Appointments schema (migration 0006), seed and PersonDirectory on the real Postgres."""

import os
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from appointments.tables import appointment_booking, appointments_metadata
from data_access.person_directory import MainPersonDirectory

pytestmark = pytest.mark.integration


def _url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql+psycopg://kk:kk@localhost:5432/kk")


@pytest.fixture
async def pg_engine():
    engine = create_async_engine(_url())
    yield engine
    await engine.dispose()


@pytest.fixture
async def pg_session_factory(pg_engine):
    return async_sessionmaker(pg_engine, expire_on_commit=False)


def _snapshot(sync_conn):
    insp = inspect(sync_conn)
    return {t: {c["name"] for c in insp.get_columns(t)} for t in insp.get_table_names()}


async def test_migration_matches_package_metadata(pg_engine):
    async with pg_engine.connect() as conn:
        db = await conn.run_sync(_snapshot)
    expected = {t.name: {c.name for c in t.columns}
                for t in appointments_metadata.sorted_tables if t.name != "person"}
    assert expected, "no appointments tables in metadata"
    for name, cols in expected.items():
        assert db.get(name) == cols, name
    assert "revoke_idempotency_key" in db["profile_fact"]


async def test_partial_index_blocks_double_booking_in_postgres(pg_session_factory):
    async with pg_session_factory() as s:
        practice_id = await s.scalar(text("SELECT id FROM practice ORDER BY id LIMIT 1"))
        assert practice_id, "practice seed missing (run make reset-demo)"
        await s.execute(text("DELETE FROM appointment_booking WHERE slot_id = 'SLOT-TX-1'"))
        await s.commit()

    def row(i: str, status: str):
        return {"id": f"BK-TX-{i}", "person_id": "P101", "slot_id": "SLOT-TX-1",
                "practice_id": practice_id, "start": datetime(2026, 11, 2, 9, tzinfo=UTC),
                "status": status, "idempotency_key": f"tx-{i}",
                "created_at": datetime(2026, 10, 30, tzinfo=UTC)}

    try:
        async with pg_session_factory() as s:
            await s.execute(appointment_booking.insert(), [row("1", "booked")])
            await s.commit()
        async with pg_session_factory() as s:
            with pytest.raises(IntegrityError):
                await s.execute(appointment_booking.insert(), [row("2", "booked")])
            await s.rollback()
            # a cancelled booking on the same slot is allowed
            await s.execute(appointment_booking.insert(), [row("3", "cancelled")])
            await s.commit()
    finally:
        async with pg_session_factory() as s:
            await s.execute(text("DELETE FROM appointment_booking WHERE slot_id = 'SLOT-TX-1'"))
            await s.commit()


async def test_main_person_directory_reads_master_data(pg_session_factory):
    directory = MainPersonDirectory(pg_session_factory)
    p = await directory.get("P101")
    assert p and p.display_name == "Lena Brandt" and p.has_car is True
    assert p.current_address_ref == {"home": "A-P101-home", "work": "A-P101-work"}
    assert p.address_valid_from["home"] == date(2015, 1, 1)
    p102 = await directory.get("P102")
    assert p102.current_address_ref == {"home": "A-P102-home", "work": None}
    assert await directory.get("P999") is None
    assert [x.id for x in await directory.list_demo()] == ["P101", "P102", "P103"]


async def test_reset_clears_bookings_and_conversation_facts_but_not_seed_facts(settings_demo):
    from infra.seed.reset_demo import reset_demo

    engine = create_async_engine(_url())
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as s:
        await s.execute(text(
            "INSERT INTO profile_fact (id, person_id, key, value, source, conversation_id, "
            "valid_from, idempotency_key) VALUES ('PF-conv-tx', 'P101', 'has_car', 'false', "
            "'conversation', 'c1', now(), 'conv-tx')"))
        await s.commit()
    await reset_demo(settings_demo)
    async with sf() as s:
        assert await _count(s, "profile_fact WHERE source = 'conversation'") == 0
        assert await _count(s, "profile_fact WHERE source = 'master_data'") == 2
        assert await _count(s, "appointment_booking") == 0
        assert await _count(s, "practice") > 0
    await engine.dispose()


async def _count(s: AsyncSession, frm: str) -> int:
    return int(await s.scalar(text(f"SELECT count(*) FROM {frm}")) or 0)
