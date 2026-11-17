"""The demo's happy path through the real chat: a confirmed callback shows up in the
service cockpit's read model, written by the running service-worker container."""

import asyncio
import os

import pytest

from data_access import ServiceRepository, make_engine, make_session_factory
from tests.end_to_end.conftest import confirm
from tests.integration.conftest import care_flow_until_pending

pytestmark = pytest.mark.e2e


async def _wait_for_callback(conversation_id: str, timeout_s: float = 20):
    engine = make_engine(os.environ.get("DATABASE_URL",
                                        "postgresql+psycopg://kk:kk@localhost:5432/kk"))
    try:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_s
        while loop.time() < deadline:
            async with make_session_factory(engine)() as s:
                repo = ServiceRepository(s)
                mine = [e for e in await repo.inbox("callback")
                        if e.conversation_id == conversation_id]
                if mine:
                    return mine[0], await repo.callback_details(mine[0].ref_id)
            await asyncio.sleep(1)
        return None, None
    finally:
        await engine.dispose()


def test_confirmed_callback_appears_in_cockpit(api):
    session, cid = care_flow_until_pending(api)
    done = confirm(api, session, cid, "approve")
    assert "Rückruf" in done.answer
    entry, details = asyncio.run(_wait_for_callback(session["conversation_id"]))
    assert entry is not None, "callback did not reach the service cockpit"
    assert entry.title.startswith("Rückruf angefragt")
    assert details is not None and details.name == "Erika Muster"
