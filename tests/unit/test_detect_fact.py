import pytest

from domain.profile_facts import detect_fact

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("text,expected", [
    ("Ich habe kein Auto.", ("has_car", "false")),
    ("Ich habe kein Auto mehr", ("has_car", "false")),
    ("Merken Sie sich bitte, dass ich kein Auto habe.", ("has_car", "false")),
    ("Ich habe ein Auto.", ("has_car", "true")),
    ("Rufen Sie mich lieber vormittags an", ("preferred_contact_time", "morning")),
    ("Ich bin nachmittags besser erreichbar, bitte rufen Sie mich dann an",
     ("preferred_contact_time", "afternoon")),
    ("Meine Mutter hat kein Auto", None),  # not about the person
    ("Mein Vater ist vormittags erreichbar", None),
    ("Meine Mutter braucht Hilfe, sie hat kein Auto.", None),
    ("Ich brauche Hilfe beim Waschen.", None),
    ("", None),
    ("Habe ich ein Auto?", None),
    ("Ich habe ein Auto, oder?", None),
    ("Ich habe mein Auto verkauft", None),
    ("Ich fahre mein Auto nicht mehr", None),
    ("Ich habe ein Auto gesehen", None),
    ("Ich brauche kein Auto", None),
    ("Ich habe nicht kein Auto", None),
    ("Ich bin vormittags nicht erreichbar", None),
    ("Rufen Sie mich nicht vormittags an", None),
])
def test_detect_fact(text, expected):
    assert detect_fact(text) == expected
