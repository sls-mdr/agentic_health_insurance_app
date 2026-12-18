from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest

from appointments.slots import generate_slots, slots_between

pytestmark = pytest.mark.unit
TZ = ZoneInfo("Europe/Berlin")


def test_generator_is_deterministic():
    d = date(2026, 12, 21)
    assert generate_slots("PR-GP-01", d) == generate_slots("PR-GP-01", d)


def test_weekdays_only_and_bounds():
    assert generate_slots("PR-GP-01", date(2026, 12, 20)) == []
    assert generate_slots("PR-GP-01", date(2026, 12, 19)) == []
    slots = generate_slots("PR-GP-01", date(2026, 12, 21))
    assert 4 <= len(slots) <= 10
    assert all(time(8) <= s.start.timetz().replace(tzinfo=None) <= time(17, 30) for s in slots)
    assert all(
        s.start.tzinfo == ZoneInfo("Europe/Berlin") and s.start.minute in (0, 30) for s in slots
    )
    assert len({s.id for s in slots}) == len(slots)
    assert slots == sorted(slots, key=lambda s: s.start)


def test_slot_id_format():
    s = generate_slots("PR-GP-01", date(2026, 12, 21))[0]
    assert s.id == f"PR-GP-01-{s.start:%Y%m%d%H%M}"


def test_slots_between_range():
    start = datetime(2026, 12, 21, 12, 0, tzinfo=TZ)
    end = datetime(2026, 12, 23, 12, 0, tzinfo=TZ)
    got = slots_between("PR-GP-01", start, end)
    assert got and all(start <= s.start < end for s in got)
    expected = [
        s
        for d in (date(2026, 12, 21), date(2026, 12, 22), date(2026, 12, 23))
        for s in generate_slots("PR-GP-01", d)
        if start <= s.start < end
    ]
    assert got == expected
