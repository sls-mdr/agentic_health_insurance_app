"""Fixtures for the lite shell tests (self-contained: exported with the exam repo)."""

from datetime import datetime

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from appointments.models import TravelLeg
from appointments.seed_hamburg import seed_appointments
from appointments.service import AppointmentService
from appointments.slots import TZ
from appointments.store_sql import SqlAppointmentStore, SqlMemoryStore, SqlPersonDirectory
from appointments.tables import appointments_metadata

NOW = datetime(2026, 12, 21, 7, 30, tzinfo=TZ)  # a Monday morning


class TravelStub:
    """TravelProvider without network: fixed durations, records every call."""

    DURATIONS = {"transit": 20, "car": 12, "bike": 15, "foot": 40}

    def __init__(self):
        self.requests: list[tuple] = []

    async def leg(self, origin, dest, mode, depart_at):
        self.requests.append((origin, dest, mode, depart_at))
        return TravelLeg(mode=mode, status="ok", duration_min=self.DURATIONS[mode])


@pytest.fixture
async def session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    async with engine.begin() as conn:
        await conn.run_sync(appointments_metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as s:
        await seed_appointments(s, person_rows=True)
        await s.commit()
    yield sf
    await engine.dispose()


@pytest.fixture
def travel():
    return TravelStub()


@pytest.fixture
def store(session_factory):
    return SqlAppointmentStore(session_factory)


@pytest.fixture
def service_factory(session_factory, travel):
    cache: dict = {}

    def make() -> AppointmentService:
        return AppointmentService(
            SqlAppointmentStore(session_factory),
            SqlMemoryStore(session_factory),
            travel,
            SqlPersonDirectory(session_factory),
            clock=lambda: NOW,
            travel_cache=cache,
        )

    return make
