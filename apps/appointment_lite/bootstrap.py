"""Start-up of the lite shell: SQLite database, seed, service factory, checkpointer.

One SQLite file (``db_path``) holds the appointment tables and the LangGraph checkpoints.
The first start creates the schema and seeds the Hamburg demo data; later starts reuse it.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from appointment_lite.settings import LiteSettings
from appointments.models import GeoPoint, Mode, TravelLeg
from appointments.seed_hamburg import seed_appointments
from appointments.service import AppointmentService
from appointments.slots import TZ
from appointments.store_sql import SqlAppointmentStore, SqlMemoryStore, SqlPersonDirectory
from appointments.tables import appointments_metadata, practice
from appointments.travel import (
    CachedTravel,
    OsrmClient,
    TransitousClient,
    TravelPlanner,
    make_http_client,
)

logger = logging.getLogger("appointment_lite")


class HttpTravel:
    """Opens a short-lived HTTP client per leg, so no client outlives an event loop."""

    async def leg(
        self, origin: GeoPoint, dest: GeoPoint, mode: Mode, depart_at: datetime
    ) -> TravelLeg:
        async with make_http_client() as http:
            planner = TravelPlanner(TransitousClient(http), OsrmClient(http))
            return await planner.leg(origin, dest, mode, depart_at)


async def _log_event(event_type: str, payload: dict) -> None:
    # payloads hold only IDs and codes (no addresses)
    logger.info("event %s %s", event_type, payload)


@dataclass
class LiteRuntime:
    engine: AsyncEngine
    session_factory: async_sessionmaker
    checkpointer: AsyncSqliteSaver
    travel: Any
    travel_cache: dict = field(default_factory=dict)

    @property
    def store(self) -> SqlAppointmentStore:
        return SqlAppointmentStore(self.session_factory)

    @property
    def memory(self) -> SqlMemoryStore:
        return SqlMemoryStore(self.session_factory)

    @property
    def persons(self) -> SqlPersonDirectory:
        return SqlPersonDirectory(self.session_factory)

    def service_factory(self) -> AppointmentService:
        return AppointmentService(
            self.store,
            self.memory,
            self.travel,
            self.persons,
            on_event=_log_event,
            clock=lambda: datetime.now(TZ),
            travel_cache=self.travel_cache,
        )


async def prepare_database(engine: AsyncEngine, session_factory: async_sessionmaker) -> None:
    """create_all, then seed once (only into an empty practice table)."""
    async with engine.begin() as conn:
        await conn.run_sync(appointments_metadata.create_all)
    async with session_factory() as s:
        count = (await s.execute(select(func.count()).select_from(practice))).scalar_one()
        if count == 0:
            await seed_appointments(s, person_rows=True)
            await s.commit()


@asynccontextmanager
async def lite_runtime(settings: LiteSettings, travel: Any = None) -> AsyncIterator[LiteRuntime]:
    """Database, seed and checkpointer for one event loop; closes them on exit.

    ``travel`` defaults to the real services (Transitous, OSRM) with a 1 h cache.
    """
    path = Path(settings.db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # NullPool: no pooled aiosqlite connection is shared across event loops
    engine = create_async_engine(f"sqlite+aiosqlite:///{path}", poolclass=NullPool)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        await prepare_database(engine, session_factory)
        async with AsyncSqliteSaver.from_conn_string(str(path)) as checkpointer:
            yield LiteRuntime(
                engine,
                session_factory,
                checkpointer,
                travel if travel is not None else CachedTravel(HttpTravel()),
            )
    finally:
        await engine.dispose()
