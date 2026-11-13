from datetime import date

import pytest

from domain import InsuredProfile
from model_gateway import ModelRole
from security.cloud_filter import filter_for_role, scrub_text

pytestmark = pytest.mark.unit


@pytest.fixture
def profile() -> InsuredProfile:
    return InsuredProfile(id="P005", first_name="Erika", last_name="Muster",
                          birth_date=date(1950, 4, 2), insurance_number="A123456789",
                          phone="0151 2345678", has_car=False, care_level=None,
                          home_postal_code="04109", home_city="Leipzig", region="Sachsen")


def test_cloud_role_keeps_only_allowed(profile):
    out = filter_for_role(ModelRole.CLOUD_REASONING,
                          {"support_need": "Hilfe beim Waschen", "insurance_number": "A123456789",
                           "first_name": "Erika"},
                          frozenset({"support_need", "insurance_number"}))
    assert out == {"support_need": "Hilfe beim Waschen"}


def test_private_role_unchanged():
    d = {"insurance_number": "A123456789", "nested": {"a": 1}}
    out = filter_for_role(ModelRole.PRIVATE_DATA, d, frozenset())
    assert out == d and out["nested"] is not d["nested"]


def test_scrub_text(profile):
    s = scrub_text("Ich bin Erika Muster, geb. 02.04.1950, Nr. A123456789. "
                   "Meine Mutter braucht Hilfe.", profile)
    assert "Erika" not in s and "Muster" not in s and "A123456789" not in s
    assert "02.04.1950" not in s and "Meine Mutter braucht Hilfe." in s


def test_scrub_text_other_numbers_and_iso_date_and_phone(profile):
    s = scrub_text("erika, 1950-04-02, Tel 0151 2345678, Nachbar B987654321", profile)
    assert s == "[NAME], [GEBURTSDATUM], Tel [TELEFON], Nachbar [VERSICHERTENNUMMER]"
