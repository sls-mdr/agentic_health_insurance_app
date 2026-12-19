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


@pytest.fixture
async def session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(appointments_metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as s:
        await seed_appointments(s, person_rows=True)
        await s.commit()
    yield sf
    await engine.dispose()


class TravelSpy:
    """Fake TravelProvider: fixed durations per mode, records every call."""

    DURATIONS = {"transit": 20, "car": 12, "bike": 15, "foot": 40}

    def __init__(self, down_modes: frozenset[str] = frozenset()):
        self.down_modes = down_modes
        self.requests: list[tuple] = []

    @property
    def calls(self) -> int:
        return len(self.requests)

    async def leg(self, origin, dest, mode, depart_at):
        self.requests.append((origin, dest, mode, depart_at))
        if mode in self.down_modes:
            return TravelLeg(mode=mode, status="unavailable")
        return TravelLeg(mode=mode, status="ok", duration_min=self.DURATIONS[mode])


class PatchablePersons:
    """PersonDirectory over the SQL seed whose address refs can be changed in tests."""

    def __init__(self, inner):
        self._inner = inner
        self._refs: dict[tuple[str, str], str] = {}

    def set_address_ref(self, person_id: str, kind: str, ref: str) -> None:
        self._refs[(person_id, kind)] = ref

    async def get(self, person_id):
        info = await self._inner.get(person_id)
        if info is None:
            return None
        refs = dict(info.current_address_ref)
        for (pid, kind), ref in self._refs.items():
            if pid == person_id:
                refs[kind] = ref
        return info.model_copy(update={"current_address_ref": refs})

    async def list_demo(self):
        return [await self.get(p.id) for p in await self._inner.list_demo()]


@pytest.fixture
def travel_spy():
    return TravelSpy()


@pytest.fixture
def memory(session_factory):
    return SqlMemoryStore(session_factory)


@pytest.fixture
def store(session_factory):
    return SqlAppointmentStore(session_factory)


@pytest.fixture
def persons(session_factory):
    return PatchablePersons(SqlPersonDirectory(session_factory))


@pytest.fixture
def events():
    return []


def _make_service(store, memory, travel, persons, events):
    async def on_event(event_type, payload):
        events.append((event_type, payload))

    return AppointmentService(
        store,
        memory,
        travel,
        persons,
        on_event=on_event,
        clock=lambda: datetime(2026, 12, 18, 9, 0, tzinfo=TZ),
    )


@pytest.fixture
def make_svc(store, memory, persons, events):
    """Build a service over the SQL seed with the given travel fake (fixed clock)."""
    return lambda travel: _make_service(store, memory, travel, persons, events)


@pytest.fixture
def svc(make_svc, travel_spy):
    return make_svc(travel_spy)


@pytest.fixture
def svc_down(make_svc):
    return make_svc(TravelSpy(frozenset({"transit", "car", "bike", "foot"})))
