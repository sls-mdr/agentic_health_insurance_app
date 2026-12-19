import pytest

from appointments.models import FactKey, Mode
from appointments.texts import keys, tt

pytestmark = pytest.mark.unit

REQUIRED = [
    "confirm.booking", "confirm.cancellation", "confirm.external_transfer", "confirm.fact",
    "done.booked", "done.cancelled", "done.fact_saved", "done.fact_revoked",
    "error.slot_taken", "error.slot_past", "error.travel_unavailable",
    "error.location_unknown", "error.service_down",
    "ask.start_location", "note.window_clipped", "note.travel_partial",
    "offer.save_fact", "offer.save_language",
    "fact.has_car.true", "fact.has_car.false", "fact.preferred_language.de",
    "fact.preferred_language.en", "fact.max_travel_minutes",
]


def test_locales_have_same_keys():
    assert keys("de") == keys("en")


@pytest.mark.parametrize("lang", ["de", "en"])
def test_required_keys_present(lang):
    assert set(REQUIRED) <= keys(lang)
    for mode in Mode.__args__:
        assert f"fact.preferred_mode.{mode}" in keys(lang)
    for fact in FactKey.__args__:
        assert any(k.startswith(f"fact.{fact}") for k in keys(lang))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_booking_confirmation_placeholders(lang):
    text = tt(
        "confirm.booking", lang, practice="P", when="W", start="S", mode="M",
        duration="D", shared="H",
    )
    for value in "PWSMDH":
        assert value in text
    assert "{" not in text


def test_tt_formats_params():
    assert "Hausarztpraxis X" in tt(
        "done.booked", "de", practice="Hausarztpraxis X", when="Mo 10:00"
    )


def test_tt_missing_key_raises():
    with pytest.raises(KeyError):
        tt("nope.nothing", "de")
