import pytest

from domain.master_data import MasterDataField, check_change, comparison_rows, region_for
from event_contracts.summaries import describe
from model_gateway import ModelRole
from model_gateway.policy import POLICIES, UseCase

pytestmark = pytest.mark.unit

OLD = {"street": "Lindenstraße 4", "postal_code": "10115", "city": "Berlin"}
NEW = {"street": "Rosenweg 8", "postal_code": "04109", "city": "Leipzig"}
A = MasterDataField.ADDRESS
G = MasterDataField.GENDER_ENTRY


@pytest.mark.parametrize(("patch", "status", "missing", "code"), [
    ({}, "valid", [], None),
    ({"street": "Rosenweg 8a-10"}, "valid", [], None),
    ({"city": None}, "incomplete", ["city"], None),
    ({"city": "  "}, "incomplete", ["city"], None),
    ({"street": None, "postal_code": None}, "incomplete", ["street", "postal_code"], None),
    ({"street": "Rosenweg"}, "incomplete", ["house_number"], None),
    ({"street": "8"}, "incomplete", ["street"], None),
    ({"street": "8a"}, "incomplete", ["street"], None),
    ({"postal_code": "4109"}, "invalid", [], "postal_code_format"),
    ({"postal_code": "99999"}, "invalid", [], "postal_code_not_supported"),
])
def test_address_rules(patch, status, missing, code):
    check = check_change(A, NEW | patch, OLD)
    assert (check.status, check.missing, check.code) == (status, missing, code)


def test_valid_address_is_normalised():
    check = check_change(A, NEW | {"street": " Rosenweg   8 "}, OLD)
    assert (check.before, check.after) == (OLD, NEW)


def test_same_address_is_unchanged():
    assert check_change(A, OLD | {"street": " lindenstraße  4 "}, OLD).status == "unchanged"


def test_gender_rules():
    current = {"value": "divers"}
    assert check_change(G, {"value": "unbekannt"}, current).code == "unknown_gender_entry"
    assert check_change(G, {}, current).missing == ["value"]
    assert check_change(G, {"value": "Divers"}, current).status == "unchanged"
    valid = check_change(G, {"value": "Weiblich"}, current)
    assert (valid.status, valid.after) == ("valid", {"value": "weiblich"})


def test_insurance_status_always_needs_proof():
    check = check_change(MasterDataField.INSURANCE_STATUS, {"value": "familienversichert"},
                         {"value": "pflichtversichert"})
    assert (check.status, check.code, check.after) == ("not_allowed", "proof_required", {})


def test_region_and_comparison():
    assert region_for("04109") == "Sachsen" and region_for("99999") is None
    assert comparison_rows(A, OLD, NEW)[0] == {
        "Angabe": "Straße und Hausnummer", "Bisher": "Lindenstraße 4", "Neu": "Rosenweg 8"}
    assert comparison_rows(A, {}, NEW)[2] == {"Angabe": "Ort", "Bisher": "–", "Neu": "Leipzig"}


def test_master_data_only_reaches_the_private_model():
    policy = POLICIES[UseCase.MASTER_DATA_CHANGE]
    assert set(policy.roles.values()) == {ModelRole.PRIVATE_DATA} and not policy.cloud_fields
    assert policy.confirmation_tools == {"update_master_data"}


def test_changed_event_text_names_field_and_reference():
    text = describe("master_data.changed", {"change_id": "MD-1", "field": "address",
                                            "changed_parts": ["street"], "street": "Rosenweg 8"})
    assert text == "Stammdaten geändert: Adresse · Vorgang MD-1"
