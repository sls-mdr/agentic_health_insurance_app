import pytest

from appointments.language import choose_language, detect_language

pytestmark = pytest.mark.unit


def test_input_language_beats_memory():
    assert choose_language("Ich brauche einen Termin beim Hautarzt", None, "en")[0] == "de"
    assert choose_language("I need an appointment with a dermatologist", None, "de")[0] == "en"


def test_short_or_mixed_input_keeps_last_clear():
    assert choose_language("ok", "en", None) == ("en", "en")
    assert choose_language("10:30", "de", "en") == ("de", "de")
    assert detect_language("Hi, ich brauche Termin") in (None, "de")


def test_fallbacks_preferred_then_german():
    assert choose_language("ok", None, "en")[0] == "en"
    assert choose_language("ok", None, None)[0] == "de"
    assert choose_language("ok", None, "fr")[0] == "de"


def test_new_last_clear_follows_detection():
    assert choose_language("I need an appointment with a dermatologist", "de", None) == ("en", "en")
    assert choose_language("ok", None, "en") == ("en", None)


def test_detect_language_edge_cases():
    assert detect_language("") is None
    assert detect_language("ja bitte") is None
    assert detect_language("12:30 am 14.01. 2026") is None
    assert detect_language("Können Sie mir bitte einen Termin für Dienstag geben") == "de"
    assert detect_language("Zwei Wörter für Straße") in (None, "de")
    assert detect_language("Please book the appointment for me on Tuesday") == "en"
