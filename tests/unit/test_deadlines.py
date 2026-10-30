from datetime import date

import pytest

from domain.deadlines import DeadlineInput, calculate_deadline, is_federal_holiday

pytestmark = pytest.mark.unit


def test_dispatch_plus_four_then_easter_monday_shift():
    r = calculate_deadline(DeadlineInput(dispatch_date=date(2026, 3, 2), received_date=None,
                                         legal_remedy_status="present"))
    # Bekanntgabe Fri 06.03.2026 → +1 month Mon 06.04.2026 = Easter Monday → Tue 07.04.2026
    assert r.deadline == date(2026, 4, 7) and r.rule == "§ 84 Abs. 1 SGG"
    assert any("06.03.2026" in s.value for s in r.steps)
    assert r.status == "calculated"


def test_month_end_and_weekend_shift():
    r = calculate_deadline(DeadlineInput(dispatch_date=None, received_date=date(2026, 1, 31),
                                         legal_remedy_status="present"))
    assert r.deadline == date(2026, 3, 2)  # 28.02.2026 is a Saturday


def test_missing_remedy_one_year_and_whit_monday():
    r = calculate_deadline(DeadlineInput(dispatch_date=None, received_date=date(2026, 5, 15),
                                         legal_remedy_status="missing"))
    assert r.deadline == date(2027, 5, 18) and r.rule == "§ 66 Abs. 2 SGG"


def test_unclear_remedy_gives_no_date():
    r = calculate_deadline(DeadlineInput(dispatch_date=date(2026, 3, 2), received_date=None,
                                         legal_remedy_status="unclear"))
    assert r.status == "not_determinable" and r.deadline is None
    assert r.reason == "legal_remedy_unclear"


def test_no_start_date():
    r = calculate_deadline(DeadlineInput(dispatch_date=None, received_date=None,
                                         legal_remedy_status="present"))
    assert r.reason == "no_start_date"


def test_received_date_wins_over_dispatch():
    r = calculate_deadline(DeadlineInput(dispatch_date=date(2026, 3, 2),
                                         received_date=date(2026, 3, 3),
                                         legal_remedy_status="present"))
    assert r.deadline == date(2026, 4, 7)  # Good Friday → Sat → Sun → Easter Monday → Tue
    shifts = [s for s in r.steps if "§ 64 Abs. 3 SGG" in s.value]
    assert len(shifts) == 4


def test_only_federal_holidays():
    assert is_federal_holiday(date(2026, 10, 3))       # Tag der Deutschen Einheit
    assert not is_federal_holiday(date(2026, 1, 6))    # Heilige Drei Könige: regional only


def test_seed_notice_n001():
    r = calculate_deadline(DeadlineInput(dispatch_date=date(2026, 10, 12), received_date=None,
                                         legal_remedy_status="present"))
    assert r.deadline == date(2026, 11, 16)  # matches the leaflet example
