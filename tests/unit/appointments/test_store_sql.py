from datetime import date, datetime, timedelta, timezone

import pytest

from appointments.models import AppointmentError, Slot
from appointments.slots import slots_between
from appointments.store_sql import SqlAppointmentStore, SqlMemoryStore, SqlPersonDirectory

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)
LATER = NOW + timedelta(hours=1)
LATEST = NOW + timedelta(hours=2)


def future_slot(practice_id: str, n: int = 0) -> Slot:
    return slots_between(practice_id, NOW, NOW + timedelta(days=14))[n]


@pytest.fixture
def store(session_factory):
    return SqlAppointmentStore(session_factory)


@pytest.fixture
def memory(session_factory):
    return SqlMemoryStore(session_factory)


def _kw(key: str, now=NOW, expected="__none__"):
    return dict(
        expected=expected,
        source="conversation",
        conversation_id="c1",
        confirmation_reference="r1",
        idempotency_key=key,
        now=now,
    )


async def test_practices_and_contacts(store):
    assert len(await store.practices(None)) == 20
    assert len(await store.practices("orthopedics")) == 2
    assert (await store.practice("PR-GP-01")).location.lat > 53
    assert await store.practice("nope") is None
    assert [c.practice_id for c in await store.contacts("P102")] == ["PR-GP-03", "PR-ORT-02"]
    locs = {x.kind: x for x in await store.start_locations("P101")}
    assert locs["home"].address_ref == "A-P101-home"
    assert {x.kind for x in await store.start_locations("P102")} == {"home"}


async def test_book_is_idempotent(store):
    slot = future_slot("PR-GP-01")
    b1, new1 = await store.book("P101", slot, "conf-1", NOW)
    b2, new2 = await store.book("P101", slot, "conf-1", NOW)
    assert (b1.id, new1, new2) == (b2.id, True, False)
    assert b1.id.startswith("B-") and len(b1.id) == 12


async def test_idempotency_key_of_other_person_is_slot_taken(store):
    await store.book("P101", future_slot("PR-GP-01"), "conf-1", NOW)
    with pytest.raises(AppointmentError, match="slot_taken"):
        await store.book("P102", future_slot("PR-GP-01", 1), "conf-1", NOW)


async def test_second_person_gets_slot_taken(store):
    slot = future_slot("PR-GP-01")
    await store.book("P101", slot, "conf-1", NOW)
    with pytest.raises(AppointmentError, match="slot_taken"):
        await store.book("P102", slot, "conf-2", NOW)


async def test_past_slot_is_rejected(store):
    slot = future_slot("PR-GP-01")
    with pytest.raises(AppointmentError, match="slot_past"):
        await store.book("P101", slot, "conf-3", slot.start)


async def test_unknown_slot_is_rejected(store):
    s = future_slot("PR-GP-01")
    bad = Slot.make("PR-GP-01", s.start + timedelta(minutes=7))
    with pytest.raises(AppointmentError, match="slot_unknown"):
        await store.book("P101", bad, "k", NOW)


async def test_cancel_frees_slot_and_only_owner_may_cancel(store):
    b, _ = await store.book("P101", future_slot("PR-GP-01"), "conf-1", NOW)
    with pytest.raises(AppointmentError, match="not_owner"):
        await store.cancel("P102", b.id, NOW)
    with pytest.raises(AppointmentError, match="not_owner"):
        await store.cancel("P101", "B-unknown000", NOW)
    cancelled = await store.cancel("P101", b.id, LATER)
    assert cancelled.status == "cancelled" and cancelled.cancelled_at == LATER
    with pytest.raises(AppointmentError, match="already_cancelled"):
        await store.cancel("P101", b.id, LATER)
    await store.book("P102", future_slot("PR-GP-01"), "conf-2", NOW)


async def test_bookings_and_booked_slot_ids_utc_aware(store):
    slot = future_slot("PR-GP-01")
    b, _ = await store.book("P101", slot, "k1", NOW)
    listed = await store.bookings("P101")
    assert [x.id for x in listed] == [b.id]
    assert listed[0].start == slot.start and listed[0].start.utcoffset() == timedelta(0)
    assert listed[0].created_at > NOW - timedelta(seconds=1)  # aware comparison works
    end = NOW + timedelta(days=14)
    assert await store.booked_slot_ids(["PR-GP-01"], NOW, end) == {slot.id}
    assert await store.booked_slot_ids(["PR-GP-02"], NOW, end) == set()
    await store.cancel("P101", b.id, NOW)
    assert await store.booked_slot_ids(["PR-GP-01"], NOW, end) == set()
    assert await store.bookings("P101") == []
    assert len(await store.bookings("P101", include_cancelled=True)) == 1


async def test_fact_history_and_revoke(memory):
    f1 = await memory.save("P101", "has_car", "false", **_kw("k1"))
    assert f1.id.startswith("PF-")
    await memory.save("P101", "has_car", "true", **_kw("k2", LATER, "false"))
    hist = await memory.history("P101", "has_car")
    assert [f.value for f in hist] == ["false", "true"] and hist[0].valid_to == LATER
    assert (await memory.current("P101"))["has_car"].value == "true"
    assert await memory.save("P101", "has_car", None, **_kw("k3", LATEST, "true")) is None
    assert "has_car" not in await memory.current("P101")


async def test_save_idempotent_and_equal_value(memory):
    a = await memory.save("P101", "has_car", "false", **_kw("k1"))
    b = await memory.save("P101", "has_car", "false", **_kw("k1"))
    assert a.id == b.id
    c = await memory.save("P101", "has_car", "false", **_kw("k9", LATER, "false"))
    assert c.id == a.id and len(await memory.history("P101", "has_car")) == 1


async def test_stale_expected_value(memory):
    with pytest.raises(AppointmentError, match="stale_value"):
        await memory.save(
            "P102", "preferred_time_of_day", "afternoon", **_kw("k", expected="afternoon")
        )
    with pytest.raises(AppointmentError, match="stale_value"):
        await memory.save("P102", "preferred_time_of_day", "afternoon", **_kw("k"))
    with pytest.raises(AppointmentError, match="stale_value"):
        await memory.save("P101", "has_car", "true", **_kw("k", expected="false"))


async def test_unknown_fact_key_rejected(memory):
    with pytest.raises(AppointmentError, match="invalid_fact"):
        await memory.save("P101", "religion", "x", **_kw("k"))


async def test_seed_facts_are_current(memory):
    cur = await memory.current("P103")
    assert cur["preferred_language"].value == "en"
    assert cur["preferred_language"].source == "master_data"
    assert cur["preferred_language"].valid_from.tzinfo is not None


async def test_person_directory(session_factory):
    d = SqlPersonDirectory(session_factory)
    persons = await d.list_demo()
    assert [p.id for p in persons] == ["P101", "P102", "P103"]
    p101 = await d.get("P101")
    assert p101.display_name == "Lena Brandt"
    assert p101.current_address_ref == {"home": "A-P101-home", "work": "A-P101-work"}
    assert p101.address_valid_from == {"home": date(2015, 1, 1), "work": date(2015, 1, 1)}
    assert (await d.get("P102")).current_address_ref["work"] is None
    assert await d.get("P999") is None


async def test_revoke_replay_is_noop(memory):
    await memory.save("P101", "has_car", "true", **_kw("k1"))
    assert await memory.save("P101", "has_car", None, **_kw("k2", LATER, "true")) is None
    assert await memory.save("P101", "has_car", None, **_kw("k2", LATER, "true")) is None
    assert "has_car" not in await memory.current("P101")
    with pytest.raises(AppointmentError, match="stale_value"):
        await memory.save("P101", "has_car", None, **_kw("k3", LATEST, "true"))


async def test_save_replay_other_person_rejected(memory):
    await memory.save("P101", "has_car", "true", **_kw("k1"))
    with pytest.raises(AppointmentError, match="stale_value"):
        await memory.save("P102", "has_car", "true", **_kw("k1"))
    assert "has_car" not in await memory.current("P102")
    with pytest.raises(AppointmentError, match="stale_value"):
        await memory.save("P101", "preferred_mode", "car", **_kw("k1"))
