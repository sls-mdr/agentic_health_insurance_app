import pytest

from domain.care import CareSlots, merge_slots, next_missing_slot

pytestmark = pytest.mark.unit


def test_required_slots_first():
    assert next_missing_slot(CareSlots(), []) == "care_role"
    assert next_missing_slot(CareSlots(care_role="relative"), ["care_role"]) == "support_need"


def test_living_situation_only_for_relatives():
    s = CareSlots(care_role="self", support_need="Waschen", has_care_level=True)
    assert next_missing_slot(s, ["care_role", "support_need"]) is None
    r = CareSlots(care_role="relative", support_need="Waschen", has_care_level=False)
    assert next_missing_slot(r, ["care_role"]) == "living_situation"


def test_asked_slots_are_skipped():
    s = CareSlots(care_role="self", support_need="x")
    assert next_missing_slot(s, ["has_care_level"]) is None


def test_max_three_questions():
    assert next_missing_slot(CareSlots(care_role="relative", support_need="x"),
                             ["a", "b", "c"]) is None


def test_required_slot_asked_again_never_loops():
    # a slot already asked once is never asked again, even if still missing
    assert next_missing_slot(CareSlots(care_role="self"), ["support_need"]) == "has_care_level"
    assert next_missing_slot(CareSlots(care_role="self", has_care_level=True),
                             ["support_need"]) is None


def test_merge_new_values_win():
    old = CareSlots(care_role="self", support_need="a")
    assert merge_slots(old, CareSlots(support_need="b")) == CareSlots(care_role="self",
                                                                      support_need="b")
