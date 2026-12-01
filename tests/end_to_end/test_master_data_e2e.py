"""The talk's main scene through the real chat: the address changes while Kafka is down, and
the cockpit shows the change with its whole trail once Kafka is back.

The tests never delete data. The address is changed back through the chat as well, so both
changes stay in the history; `make reset-demo` restores the seed before a presentation.
"""

import asyncio

import pytest

from data_access import ServiceRepository, make_engine, make_session_factory
from domain.texts import t
from tests.end_to_end.conftest import chat, confirm, new_session
from tests.integration.conftest import _db_url
from tests.support.kafka import kafka_paused

pytestmark = pytest.mark.e2e

MOVE = "Ich bin umgezogen. Meine neue Adresse ist Rosenweg 8, 04109 Leipzig."
MOVE_BACK = "Ich bin umgezogen. Meine neue Adresse ist Lindenstraße 4, 10115 Berlin."


def change_address(api, message: str):
    """Ask for the change and confirm it; returns (session, confirmation, final response)."""
    session = new_session(api, "P001")
    r = chat(api, session, message)
    assert r.pending_confirmation, r.answer
    done = confirm(api, session, r.pending_confirmation.confirmation_id, "approve")
    assert done.answer == t("master_data.changed", field="Adresse")
    return session, r.pending_confirmation, done


async def _wait_for_change(conversation_id: str, timeout_s: float = 60):
    """(before/after details, event types of the trail) from the cockpit's read model."""
    engine = make_engine(_db_url())
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout_s
    try:
        while loop.time() < deadline:
            async with make_session_factory(engine)() as s:
                repo = ServiceRepository(s)
                for entry in await repo.inbox("master_data"):
                    if entry.conversation_id == conversation_id:
                        trail = await repo.trail(entry.event_id)
                        return (await repo.master_data_details(entry.ref_id),
                                [e.event_type for e in trail])
            await asyncio.sleep(1)
        raise AssertionError("the change did not reach the service cockpit")
    finally:
        await engine.dispose()


def test_address_change_survives_kafka_outage(api):
    with kafka_paused():
        session, confirmation, _ = change_address(api, MOVE)
    try:
        rows = confirmation.data["comparison"]
        assert [row["Neu"] for row in rows] == ["Rosenweg 8", "04109", "Leipzig"]
        details, trail = asyncio.run(_wait_for_change(session["conversation_id"]))
        assert details.name == "Max Beispiel"
        assert details.before["street"] == "Lindenstraße 4"
        assert details.after["street"] == "Rosenweg 8"
        assert trail[0] == "customer.message.received" and "master_data.changed" in trail
    finally:
        change_address(api, MOVE_BACK)


def test_other_persons_move_is_not_applied(api):
    r = chat(api, new_session(api, "P001"),
             "Meine Mutter ist umgezogen. Ihre neue Adresse ist Rosenweg 8, 04109 Leipzig.")
    assert r.pending_confirmation is None, r.answer


def test_stored_master_data_can_be_shown(api):
    r = chat(api, new_session(api, "P001"), "Welche Stammdaten sind gespeichert?")
    profile = next(tr for tr in r.tool_results if tr.tool_name == "get_insured_profile")
    assert profile.facts["values"]["address"]["street"] == "Lindenstraße 4"
