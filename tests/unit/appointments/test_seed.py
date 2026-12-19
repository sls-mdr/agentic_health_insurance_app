import re
from collections import Counter

import pytest

from appointments.seed_hamburg import CONTACTS, DEMO_PERSONS, FACTS, PRACTICES
from appointments.specialties import SPECIALTIES, match_specialty

pytestmark = pytest.mark.unit


def test_twenty_practices_with_ten_general():
    assert len(PRACTICES) == 20
    assert Counter(p.specialty for p in PRACTICES)["general_practice"] == 10
    assert all(
        n == 2
        for s, n in Counter(p.specialty for p in PRACTICES).items()
        if s != "general_practice"
    )
    assert set(SPECIALTIES) == {p.specialty for p in PRACTICES}


def test_two_english_speaking_gps():
    assert (
        sum(1 for p in PRACTICES if p.specialty == "general_practice" and "en" in p.languages) >= 2
    )


def test_gp_in_each_demo_district():
    districts = {p.district for p in PRACTICES if p.specialty == "general_practice"}
    assert {"Eimsbüttel", "HafenCity", "Wandsbek", "Altona"} <= districts


def test_practices_inside_hamburg():
    assert all(53.39 < p.location.lat < 53.74 and 9.73 < p.location.lon < 10.33 for p in PRACTICES)


def test_practice_ids_unique():
    assert len({p.id for p in PRACTICES}) == 20
    assert all(re.fullmatch(r"PR-(GP|ORT|DER|ENT|EYE|GYN)-\d\d", p.id) for p in PRACTICES)


def test_match_specialty_synonyms():
    for text, key in [
        ("Hautarzt", "dermatology"),
        ("dermatologist", "dermatology"),
        ("ENT", "ent"),
        ("Frauenaerztin", "gynecology"),
        ("GP", "general_practice"),
        ("Augenarzt", "ophthalmology"),
        ("orthopedist", "orthopedics"),
        ("Orthopäde", "orthopedics"),
        ("Hals-Nasen-Ohren", "ent"),
        ("family doctor", "general_practice"),
        ("Gynäkologe", "gynecology"),
    ]:
        assert match_specialty(text) == key
    assert match_specialty("Zahnarzt") is None
    assert match_specialty("Termin") is None
    assert match_specialty("Patient") is None


def test_demo_persons():
    assert [p["id"] for p in DEMO_PERSONS] == ["P101", "P102", "P103"]
    taken = {
        "M123456789",
        "B987654321",
        "J555000111",
        "S444000222",
        "A123456789",
        "H222333444",
        "K777000333",
    }
    for p in DEMO_PERSONS:
        assert re.fullmatch(r"[A-Z]\d{9}", p["insurance_number"])
        assert p["insurance_number"] not in taken
        assert p["email"].endswith("@example.org")
    by = {p["id"]: p for p in DEMO_PERSONS}
    assert (
        by["P101"]["home"]["district"] == "Eimsbüttel"
        and by["P101"]["work"]["district"] == "HafenCity"
    )
    assert by["P101"]["has_car"] is True
    assert by["P102"]["home"]["district"] == "Wandsbek" and by["P102"]["work"] is None
    assert by["P102"]["has_car"] is True
    assert by["P103"]["work"]["district"] == "Ottensen"
    assert by["P103"]["home"]["district"] == "Altona" and by["P103"]["has_car"] is False


def test_contacts_and_facts():
    ids = {p.id: p for p in PRACTICES}
    assert sorted(ids[c.practice_id].specialty for c in CONTACTS if c.person_id == "P102") == [
        "general_practice",
        "orthopedics",
    ]
    assert all(c.last_visit.year == 2026 for c in CONTACTS)
    assert FACTS == [
        ("P102", "preferred_time_of_day", "morning"),
        ("P103", "preferred_language", "en"),
    ]


def test_match_specialty_accepts_its_own_keys():
    # the error result lists these keys; a model that sends one back must get a match
    for key in SPECIALTIES:
        assert match_specialty(key) == key
        assert match_specialty(key.upper()) == key
    assert match_specialty("general practice") == "general_practice"
