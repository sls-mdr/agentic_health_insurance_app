import pytest
from pydantic import ValidationError

from appointments.prompts import system_prompt
from appointments.tools import (
    TOOL_BY_NAME,
    TOOL_DEFS,
    BookAppointmentArgs,
    CalculateTravelArgs,
    GetProfileContextArgs,
    SearchAppointmentsArgs,
)

pytestmark = pytest.mark.unit


def test_seven_tools_and_confirmation_kinds():
    assert {d.name: d.confirmation for d in TOOL_DEFS} == {
        "get_profile_context": None,
        "search_practices": None,
        "calculate_travel_options": "external_transfer",
        "search_appointments": None,
        "book_appointment": "booking",
        "cancel_appointment": "cancellation",
        "save_profile_fact": "fact",
    }
    assert TOOL_BY_NAME == {d.name: d for d in TOOL_DEFS}
    assert all(d.description for d in TOOL_DEFS)


def test_no_tool_accepts_person_id():
    assert not any("person" in f for d in TOOL_DEFS for f in d.args_model.model_fields)


def test_args_forbid_extra_fields():
    for d in TOOL_DEFS:
        assert d.args_model.model_config.get("extra") == "forbid"
    with pytest.raises(ValidationError):
        GetProfileContextArgs(person_id="P101")


def test_at_most_five_practices():
    ids = [f"PR-GP-0{i}" for i in range(1, 7)]
    with pytest.raises(ValidationError):
        CalculateTravelArgs(practice_ids=ids)
    with pytest.raises(ValidationError):
        SearchAppointmentsArgs(practice_ids=ids)
    with pytest.raises(ValidationError):
        SearchAppointmentsArgs(practice_ids=[])


def test_invalid_mode_rejected():
    with pytest.raises(ValidationError):
        BookAppointmentArgs(slot_id="x", mode="plane")


@pytest.mark.parametrize("lang,name", [("de", "German"), ("en", "English")])
def test_system_prompt(lang, name):
    p = system_prompt(lang)
    assert f"Answer in {name}" in p
    assert "start_location" in p
    assert "diagnos" in p.lower()
    assert system_prompt(lang, "concise") != p


def test_system_prompt_lists_disabled_tools():
    p = system_prompt("en", "formal", ["save_profile_fact", "book_appointment"])
    assert "switched off: book_appointment, save_profile_fact." in p
    assert "switched off" not in system_prompt("en")


def test_system_prompt_confirmation_and_start_rules():
    p = system_prompt("de")
    # the graph confirms: no second confirmation in text
    assert "do not ask for permission in text first" in p
    # never guess a start location or a slot
    assert "Never pick home or work yourself" in p
    assert "never guess a slot ID" in p
    # labels are for naming specialties to the user; the tool takes the user's words
    assert "search_practices accepts the specialty in the user's words" in p
