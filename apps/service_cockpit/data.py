"""Synchronous data access for the Streamlit cockpit (wraps the async ServiceRepository)."""

import asyncio
import os
from datetime import datetime
from typing import Protocol

from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from data_access import (
    CallbackDetails,
    CockpitStats,
    MasterDataDetails,
    PersonContact,
    ServiceRepository,
    make_session_factory,
)


class InboxItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    event_id: str
    kind: str
    occurred_at: datetime
    title: str
    event_type: str
    conversation_id: str
    insured_person_id: str | None
    ref_id: str | None
    status: str
    done_at: datetime | None


class LogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    event_id: str
    occurred_at: datetime
    event_type: str
    topic: str
    summary: str | None
    conversation_id: str
    use_case: str | None
    actor_type: str
    correlation_id: str | None = None
    causation_id: str | None = None


class CockpitData(Protocol):
    def stats(self) -> CockpitStats: ...
    def inbox(self, kind: str, status: str = "open") -> list[InboxItem]: ...
    def recent_log(self, limit: int = 30) -> list[LogItem]: ...
    def callback_details(self, ref_id: str) -> CallbackDetails | None: ...
    def person_contact(self, person_id: str) -> PersonContact | None: ...
    def master_data_details(self, change_id: str) -> MasterDataDetails | None: ...
    def trail(self, event_id: str) -> list[LogItem]: ...
    def mark_done(self, event_id: str) -> None: ...


class DbCockpitData:
    """Each call opens its own short-lived engine (NullPool): Streamlit reruns are sync and
    every asyncio.run gets a fresh event loop."""

    def __init__(self, database_url: str | None = None) -> None:
        self._url = database_url or os.environ.get(
            "DATABASE_URL", "postgresql+psycopg://kk:kk@localhost:5432/kk")

    def _call(self, fn, commit: bool = False):
        async def go():
            engine = create_async_engine(self._url, poolclass=NullPool)
            try:
                async with make_session_factory(engine)() as session:
                    result = await fn(ServiceRepository(session))
                    if commit:
                        await session.commit()
                    return result
            finally:
                await engine.dispose()

        return asyncio.run(go())

    def stats(self) -> CockpitStats:
        return self._call(lambda r: r.stats())

    def inbox(self, kind: str, status: str = "open") -> list[InboxItem]:
        async def fn(r):
            return [InboxItem.model_validate(row) for row in await r.inbox(kind, status)]
        return self._call(fn)

    def recent_log(self, limit: int = 30) -> list[LogItem]:
        async def fn(r):
            return [LogItem.model_validate(row) for row in await r.recent_log(limit)]
        return self._call(fn)

    def callback_details(self, ref_id: str) -> CallbackDetails | None:
        return self._call(lambda r: r.callback_details(ref_id))

    def person_contact(self, person_id: str) -> PersonContact | None:
        return self._call(lambda r: r.person_contact(person_id))

    def master_data_details(self, change_id: str) -> MasterDataDetails | None:
        return self._call(lambda r: r.master_data_details(change_id))

    def trail(self, event_id: str) -> list[LogItem]:
        async def fn(r):
            return [LogItem.model_validate(row) for row in await r.trail(event_id)]
        return self._call(fn)

    def mark_done(self, event_id: str) -> None:
        self._call(lambda r: r.mark_done(event_id), commit=True)
