"""Rules for master-data changes (Story 7). Pure: no I/O, no model.

Values are plain dicts: an address has street (with house number), postal_code and city;
the other fields have one `value`.
"""

import re
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict

from domain.texts import t


class MasterDataField(StrEnum):
    ADDRESS = "address"
    GENDER_ENTRY = "gender_entry"
    INSURANCE_STATUS = "insurance_status"


class _Value(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AddressValue(_Value):
    street: str
    postal_code: str
    city: str


class GenderEntryValue(_Value):
    value: str


class InsuranceStatusValue(_Value):
    value: str


SCHEMAS: dict[MasterDataField, type[_Value]] = {
    MasterDataField.ADDRESS: AddressValue,
    MasterDataField.GENDER_ENTRY: GenderEntryValue,
    MasterDataField.INSURANCE_STATUS: InsuranceStatusValue,
}

GENDER_ENTRIES = ("weiblich", "männlich", "divers", "keine Angabe")

# Simplified for the prototype: real postal code areas cross state borders. The region
# decides which contact points request_callback may use.
_REGIONS = {
    "Berlin": ("10", "12", "13"), "Hamburg": ("20", "22"), "Bayern": ("80", "81", "90"),
    "Nordrhein-Westfalen": ("44", "50", "51"), "Sachsen": ("01", "04"),
    "Baden-Württemberg": ("70",), "Niedersachsen": ("30",), "Rheinland-Pfalz": ("55",),
}
_REGION_BY_PREFIX = {prefix: region for region, ps in _REGIONS.items() for prefix in ps}
_HOUSE_NUMBER = re.compile(r"\d+\s?[a-zA-Z]?([-/]\d+\s?[a-zA-Z]?)?$")
_STREET_NAME = re.compile(r"[^\W\d_]{2,}")  # at least two letters in a row


class ChangeCheck(BaseModel):
    field: MasterDataField
    status: Literal["valid", "incomplete", "invalid", "unchanged", "not_allowed"]
    missing: list[str] = []
    code: str | None = None
    before: dict[str, str]
    after: dict[str, str] = {}  # only filled when status is "valid"


def region_for(postal_code: str) -> str | None:
    return _REGION_BY_PREFIX.get(postal_code[:2])


def _clean(value: str | None) -> str:
    return " ".join((value or "").split())


def complete_street(old: str | None, new: str) -> str:
    """'Rosenweg' followed by the reply '8' means 'Rosenweg 8', not a street called '8'."""
    if old and not _HOUSE_NUMBER.search(old) and _HOUSE_NUMBER.fullmatch(_clean(new)):
        return f"{_clean(old)} {_clean(new)}"
    return new


def _address_problem(value: dict[str, str]) -> dict | None:
    if not _STREET_NAME.search(value["street"]):
        return {"status": "incomplete", "missing": ["street"]}
    if not _HOUSE_NUMBER.search(value["street"]):
        return {"status": "incomplete", "missing": ["house_number"]}
    if not re.fullmatch(r"[0-9]{5}", value["postal_code"]):
        return {"status": "invalid", "code": "postal_code_format"}
    if region_for(value["postal_code"]) is None:
        return {"status": "invalid", "code": "postal_code_not_supported"}
    return None


def check_change(field: MasterDataField, proposed: dict[str, str | None],
                 current: dict[str, str]) -> ChangeCheck:
    """Decide whether a proposed value may be offered for confirmation."""

    def result(**kw) -> ChangeCheck:
        return ChangeCheck(field=field, before=current, **kw)

    if field == MasterDataField.INSURANCE_STATUS:  # every change needs proof
        return result(status="not_allowed", code="proof_required")
    value = {k: _clean(proposed.get(k)) for k in SCHEMAS[field].model_fields}
    missing = [k for k, v in value.items() if not v]
    if missing:
        return result(status="incomplete", missing=missing)
    if field == MasterDataField.ADDRESS:
        problem = _address_problem(value)
        if problem:
            return result(**problem)
    else:
        known = {g.casefold(): g for g in GENDER_ENTRIES}
        if value["value"].casefold() not in known:
            return result(status="invalid", code="unknown_gender_entry")
        value["value"] = known[value["value"].casefold()]
    if all(_clean(current.get(k)).casefold() == v.casefold() for k, v in value.items()):
        return result(status="unchanged", code="unchanged")
    return result(status="valid", after=SCHEMAS[field](**value).model_dump())


def field_label(field: MasterDataField) -> str:
    return t(f"master_data.field.{field.value}")


def comparison_rows(field: MasterDataField, before: dict[str, str],
                    after: dict[str, str]) -> list[dict[str, str]]:
    """Before/after rows for people, in schema order."""
    return [{"Angabe": (t(f"master_data.part.{part}") if field == MasterDataField.ADDRESS
                        else field_label(field)),
             "Bisher": before.get(part) or "–", "Neu": after.get(part) or "–"}
            for part in SCHEMAS[field].model_fields]
