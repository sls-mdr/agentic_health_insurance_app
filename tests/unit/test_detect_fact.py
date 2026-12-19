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
])
def test_detect_fact(text, expected):
    assert detect_fact(text) == expected
