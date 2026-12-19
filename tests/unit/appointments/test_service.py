import json
from datetime import date, datetime, timedelta

import pytest

from appointments.models import AppointmentError
from appointments.slots import TZ, slots_between
from appointments.texts import tt
from appointments.tools import (
    BookAppointmentArgs,
    CalculateTravelArgs,
    CancelAppointmentArgs,
    SaveProfileFactArgs,
    SearchAppointmentsArgs,
    SearchPracticesArgs,
)

pytestmark = pytest.mark.unit

NOW = datetime(2026, 12, 18, 9, 0, tzinfo=TZ)  # a Friday
TODAY = NOW.date()


def _fact_kw(key: str, expected: str = "__none__") -> dict:
    return dict(
        expected=expected,
        source="conversation",
        conversation_id="c1",
        confirmation_reference="r1",
        idempotency_key=key,
        now=NOW,
    )


def _first_slot(practice_id: str = "PR-GP-01"):
    return next(
        s for s in slots_between(practice_id, NOW, NOW + timedelta(days=14)) if s.start > NOW
    )


def _free_slot(practice_id: str = "PR-GP-01") -> str:
    return _first_slot(practice_id).id


# --- profile context -------------------------------------------------------------------


async def test_profile_context(svc, events):
    r = await svc.profile_context("P102")
    assert r["starts"] == ["home"]
    assert r["has_car"] is True
    assert r["facts"] == {"preferred_time_of_day": "morning"}
    assert r["known_practice_ids"] == ["PR-GP-03", "PR-ORT-02"]
    assert events[-1][0] == "profile.context.loaded"
    assert events[-1][1]["person_id"] == "P102"


async def test_profile_context_drops_changed_start(svc, persons):
    persons.set_address_ref("P101", "work", "A-new")
    assert (await svc.profile_context("P101"))["starts"] == ["home"]


async def test_profile_context_fact_beats_master_data(svc, memory):
    assert (await svc.profile_context("P101"))["has_car"] is True
    await memory.save("P101", "has_car", "false", **_fact_kw("k1"))
    assert (await svc.profile_context("P101"))["has_car"] is False


# --- practices -------------------------------------------------------------------------


async def test_known_practices_first(svc):
    r = await svc.search_practices("P102", SearchPracticesArgs(specialty="Orthopäde"))
    assert r["practices"][0]["known"] is True
    assert r["practices"][0]["id"] == "PR-ORT-02"


async def test_gp_search_returns_at_most_five_nearest(svc):
    r = await svc.search_practices("P101", SearchPracticesArgs(specialty="Hausarzt"))
    assert len(r["practices"]) == 5
    assert [p["distance_km"] for p in r["practices"]] == sorted(
        p["distance_km"] for p in r["practices"]
    )
    assert r["practices"][0]["id"] == "PR-GP-01"  # Eimsbüttel, next to P101's home


async def test_english_specialty(svc):
    r = await svc.search_practices("P103", SearchPracticesArgs(specialty="dermatologist"))
    assert r["specialty"] == "dermatology"


async def test_language_and_accessibility_filters(svc):
    r = await svc.search_practices("P103", SearchPracticesArgs(specialty="GP", language="en"))
    assert r["practices"] and all("en" in p["languages"] for p in r["practices"])
    r = await svc.search_practices(
        "P103", SearchPracticesArgs(specialty="GP", accessible_only=True)
    )
    assert all(p["accessible"] for p in r["practices"])


async def test_unknown_specialty(svc):
    r = await svc.search_practices("P101", SearchPracticesArgs(specialty="Zahnarzt"))
    assert r["error"] == "unknown_specialty"
    assert "dermatology" in r["specialties"]


async def test_events_carry_no_address(svc, events):
    await svc.search_practices("P101", SearchPracticesArgs(specialty="HNO"))
    await svc.search_appointments("P101", SearchAppointmentsArgs(practice_ids=["PR-ENT-01"]))
    assert [e for e, _ in events] == [
        "appointment.search.requested",
        "appointment.search.completed",
        "appointment.search.requested",
        "appointment.search.completed",
    ]
    for _, p in events:
        dumped = json.dumps(p, default=str)
        assert "street" not in dumped and "Straße" not in dumped and "lat" not in dumped


# --- travel ----------------------------------------------------------------------------


async def test_asks_for_start_when_home_and_work(svc, travel_spy):
    r = await svc.travel_options("P101", CalculateTravelArgs(practice_ids=["PR-GP-01"]))
    assert r["needs"] == "start_location"
    assert travel_spy.calls == 0


async def test_single_start_is_used_without_asking(svc, travel_spy):
    r = await svc.travel_options("P102", CalculateTravelArgs(practice_ids=["PR-GP-03"]))
    assert r["start"] == "home"
    assert travel_spy.calls == 4


async def test_travel_sends_practice_and_start_coordinates(svc, travel_spy, store):
    await svc.travel_options(
        "P103", CalculateTravelArgs(start="work", practice_ids=["PR-GP-01"], modes=["foot"])
    )
    ((origin, dest, mode, depart),) = travel_spy.requests
    work = {s.kind: s for s in await store.start_locations("P103")}["work"]
    assert origin == work.location
    assert dest == (await store.practice("PR-GP-01")).location
    assert mode == "foot"
    assert depart == datetime(2026, 12, 21, 9, 0, tzinfo=TZ)  # next working day (Monday)


async def test_departure_is_30_minutes_before_slot(svc, travel_spy):
    slot_id = _free_slot()
    await svc.travel_options(
        "P103",
        CalculateTravelArgs(
            start="home", practice_ids=["PR-GP-01"], modes=["foot"], slot_id=slot_id
        ),
    )
    slot = _first_slot()
    assert travel_spy.requests[0][3] == slot.start - timedelta(minutes=30)


async def test_fact_no_car_beats_master_data(svc, memory):
    await memory.save("P101", "has_car", "false", **_fact_kw("k1"))
    r = await svc.travel_options(
        "P101", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"])
    )
    assert all(leg["mode"] != "car" for leg in r["options"][0]["legs"])


async def test_master_data_without_car(svc):
    r = await svc.travel_options(
        "P103", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"])
    )
    assert [leg["mode"] for leg in r["options"][0]["legs"]] == ["transit", "bike", "foot"]


async def test_preferred_mode_first(svc, memory):
    await memory.save("P102", "preferred_mode", "bike", **_fact_kw("k2"))
    r = await svc.travel_options("P102", CalculateTravelArgs(practice_ids=["PR-GP-03"]))
    assert [leg["mode"] for leg in r["options"][0]["legs"]] == ["bike", "transit", "car", "foot"]


async def test_partial_when_some_modes_fail(make_svc, travel_spy):
    travel_spy.down_modes = frozenset({"transit"})
    svc = make_svc(travel_spy)
    r = await svc.travel_options(
        "P103", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01", "PR-GP-02"])
    )
    assert r["partial"] is True
    assert r["options"][0]["legs"][0] == {
        "mode": "transit",
        "status": "unavailable",
        "duration_min": None,
        "distance_km": None,
        "transfers": None,
        "lines": [],
    }


async def test_all_unavailable_raises(svc_down):
    with pytest.raises(AppointmentError, match="travel_unavailable"):
        await svc_down.travel_options(
            "P103", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"])
        )


async def test_changed_address_makes_start_unknown(svc, persons, travel_spy):
    persons.set_address_ref("P103", "home", "A-new")
    with pytest.raises(AppointmentError, match="location_unknown"):
        await svc.travel_options(
            "P103", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"])
        )
    assert travel_spy.calls == 0


async def test_missing_start_kind_is_unknown(svc):
    with pytest.raises(AppointmentError, match="location_unknown"):
        await svc.travel_options(
            "P102", CalculateTravelArgs(start="work", practice_ids=["PR-GP-01"])
        )


async def test_newer_address_makes_start_unknown(svc, persons):
    info = await persons.get("P103")
    newer = {**info.address_valid_from, "home": date(2026, 1, 1)}

    async def get(pid):
        return info.model_copy(update={"address_valid_from": newer})

    persons.get = get
    with pytest.raises(AppointmentError, match="location_unknown"):
        await svc.travel_options(
            "P103", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"])
        )


# --- appointments ----------------------------------------------------------------------


async def test_window_clipped_to_14_days(svc):
    r = await svc.search_appointments(
        "P101",
        SearchAppointmentsArgs(practice_ids=["PR-GP-01"], date_from=TODAY + timedelta(days=21)),
    )
    assert r["window_clipped"] is True and r["slots"]
    assert all(NOW <= s["start"] < NOW + timedelta(days=14) for s in r["slots"])


async def test_window_inside_horizon_not_clipped(svc):
    day = TODAY + timedelta(days=3)  # Monday
    r = await svc.search_appointments(
        "P101",
        SearchAppointmentsArgs(practice_ids=["PR-GP-01"], date_from=day, date_to=day),
    )
    assert r["window_clipped"] is False
    assert r["slots"] and all(s["start"].date() == day for s in r["slots"])


async def test_preferred_time_of_day_applied(svc):
    r = await svc.search_appointments("P102", SearchAppointmentsArgs(practice_ids=["PR-GP-01"]))
    assert r["slots"]
    assert all(s["start"].hour < 12 for s in r["slots"])


async def test_explicit_time_of_day_wins(svc):
    r = await svc.search_appointments(
        "P102", SearchAppointmentsArgs(practice_ids=["PR-GP-01"], time_of_day="afternoon")
    )
    assert r["slots"] and all(s["start"].hour >= 12 for s in r["slots"])


async def test_at_most_three_free_slots_per_practice(svc, store):
    first = _free_slot()
    await svc.book("P101", BookAppointmentArgs(slot_id=first), "idem-1")
    r = await svc.search_appointments(
        "P103", SearchAppointmentsArgs(practice_ids=["PR-GP-01", "PR-GP-02"])
    )
    by_practice = {}
    for s in r["slots"]:
        by_practice.setdefault(s["practice_id"], []).append(s["slot_id"])
    assert {k: len(v) for k, v in by_practice.items()} == {"PR-GP-01": 3, "PR-GP-02": 3}
    assert first not in by_practice["PR-GP-01"]


# --- booking, cancellation, facts ------------------------------------------------------


async def test_book_is_idempotent_and_emits_once(svc, events, store):
    slot_id = _free_slot()
    r1 = await svc.book("P101", BookAppointmentArgs(slot_id=slot_id), "idem-1")
    r2 = await svc.book("P101", BookAppointmentArgs(slot_id=slot_id), "idem-1")
    assert r1["status"] == "booked" and r2["status"] == "already_booked"
    assert r1["booking_id"] == r2["booking_id"]
    assert r1["practice"] == "Hausarztpraxis am Isebekkanal"
    assert len(await store.bookings("P101")) == 1
    booked = [p for e, p in events if e == "appointment.booked"]
    assert booked == [
        {
            "person_id": "P101",
            "booking_id": r1["booking_id"],
            "practice_id": "PR-GP-01",
            "slot_id": slot_id,
        }
    ]


async def test_book_taken_slot(svc):
    slot_id = _free_slot()
    await svc.book("P101", BookAppointmentArgs(slot_id=slot_id), "idem-1")
    with pytest.raises(AppointmentError, match="slot_taken"):
        await svc.book("P102", BookAppointmentArgs(slot_id=slot_id), "idem-2")


async def test_book_unknown_slot(svc):
    with pytest.raises(AppointmentError, match="slot_unknown"):
        await svc.book("P101", BookAppointmentArgs(slot_id="nonsense"), "idem-1")


async def test_book_rejects_unknown_practice(svc, events, store):
    # the generator yields slots for any prefix; the practice must exist in the store
    from appointments.slots import generate_slots

    fake = generate_slots("PR-FOO", TODAY + timedelta(days=3))[0].id
    with pytest.raises(AppointmentError, match="slot_unknown"):
        await svc.book("P101", BookAppointmentArgs(slot_id=fake), "idem-1")
    with pytest.raises(AppointmentError, match="slot_unknown"):
        await svc.booking_summary("P101", BookAppointmentArgs(slot_id=fake), "en")
    assert await store.bookings("P101") == []
    assert not any(e == "appointment.booked" for e, _ in events)


async def test_book_rejects_slot_beyond_horizon(svc, store):
    from appointments.slots import generate_slots

    late = generate_slots("PR-GP-01", TODAY + timedelta(days=17))[0].id  # Mon after horizon
    with pytest.raises(AppointmentError, match="slot_unknown"):
        await svc.book("P101", BookAppointmentArgs(slot_id=late), "idem-1")
    assert await store.bookings("P101") == []
    last_ok = generate_slots("PR-GP-01", TODAY + timedelta(days=13))[-1].id  # Thu in horizon
    assert (await svc.book("P101", BookAppointmentArgs(slot_id=last_ok), "idem-2"))[
        "status"
    ] == "booked"


async def test_cancel(svc, events):
    booked = await svc.book("P101", BookAppointmentArgs(slot_id=_free_slot()), "idem-1")
    r = await svc.cancel("P101", CancelAppointmentArgs(booking_id=booked["booking_id"]))
    assert r["status"] == "cancelled" and r["booking_id"] == booked["booking_id"]
    assert events[-1] == (
        "appointment.cancelled",
        {"person_id": "P101", "booking_id": booked["booking_id"], "practice_id": "PR-GP-01"},
    )
    with pytest.raises(AppointmentError, match="not_owner"):
        await svc.cancel("P102", CancelAppointmentArgs(booking_id=booked["booking_id"]))


async def test_save_and_revoke_fact(svc, memory, events):
    kw = dict(conversation_id="c1", confirmation_reference="conf-1")
    r = await svc.save_fact(
        "P101", SaveProfileFactArgs(key="has_car", value="false"), idempotency_key="f1", **kw
    )
    assert r == {"key": "has_car", "value": "false", "status": "saved"}
    assert (await memory.current("P101"))["has_car"].source == "conversation"
    r = await svc.save_fact(
        "P101",
        SaveProfileFactArgs(key="has_car", value=None, expected="false"),
        idempotency_key="f2",
        **kw,
    )
    assert r["status"] == "revoked"
    assert "has_car" not in await memory.current("P101")
    saved = [p for e, p in events if e == "profile.fact.saved"]
    assert [p["action"] for p in saved] == ["saved", "revoked"]
    assert all("value" not in p for p in saved)


async def test_save_fact_stale_and_invalid(svc):
    kw = dict(conversation_id="c1", confirmation_reference="conf-1")
    with pytest.raises(AppointmentError, match="stale_value"):
        await svc.save_fact(
            "P102",
            SaveProfileFactArgs(key="preferred_time_of_day", value="afternoon"),
            idempotency_key="f1",
            **kw,
        )
    with pytest.raises(AppointmentError, match="invalid_fact"):
        await svc.save_fact(
            "P101", SaveProfileFactArgs(key="has_car", value="maybe"), idempotency_key="f2", **kw
        )


# --- booking summary -------------------------------------------------------------------


async def test_booking_summary_uses_last_travel_options(svc):
    slot_id = _free_slot()
    await svc.travel_options("P101", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"]))
    text = await svc.booking_summary(
        "P101", BookAppointmentArgs(slot_id=slot_id, start="home", mode="transit"), "en"
    )
    assert text.startswith("Shall I book this appointment?")
    assert "Hausarztpraxis am Isebekkanal" in text
    assert "20 min" in text
    assert "Name and insurance number (simulated)" in text


async def test_booking_summary_without_travel(svc):
    text = await svc.booking_summary("P101", BookAppointmentArgs(slot_id=_free_slot()), "de")
    expected_tail = "Weitergegeben werden: Name und Versichertennummer (simuliert)."
    assert text.endswith(expected_tail)
    assert "Anreise: –, –" in text
    assert text == tt(
        "confirm.booking",
        "de",
        practice="Hausarztpraxis am Isebekkanal",
        when=text.split("Wann: ")[1].split(". Abfahrt")[0],
        start="–",
        mode="–",
        duration="–",
        shared="Name und Versichertennummer (simuliert)",
    )


async def test_cancellation_summary(svc):
    booked = await svc.book("P101", BookAppointmentArgs(slot_id=_free_slot()), "idem-1")
    args = CancelAppointmentArgs(booking_id=booked["booking_id"])
    text = await svc.cancellation_summary("P101", args, "de")
    assert text.startswith("Soll ich den Termin bei Hausarztpraxis am Isebekkanal am ")
    assert text.endswith(" Uhr absagen?")
    with pytest.raises(AppointmentError, match="not_owner"):
        await svc.cancellation_summary("P102", args, "de")


async def test_start_locations_are_the_valid_starts(svc):
    assert list(await svc.start_locations("P101")) == ["home", "work"]
    assert list(await svc.start_locations("P102")) == ["home"]
