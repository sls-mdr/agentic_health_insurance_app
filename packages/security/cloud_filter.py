"""Removes identifying data before anything reaches a cloud model role (Spec 4.7)."""

import copy
import re
from collections.abc import Sequence
from typing import Any

from domain import InsuredProfile
from model_gateway import ModelRole

FORBIDDEN_KEYS = frozenset({"first_name", "last_name", "name", "insurance_number", "birth_date",
                            "phone", "email", "street", "address", "insured_person_id"})

_INSURANCE_NUMBER = re.compile(r"\b[A-Z]\d{9}\b")


def filter_for_role(role: ModelRole, data: dict[str, Any],
                    allowed_fields: frozenset[str]) -> dict[str, Any]:
    if role == ModelRole.PRIVATE_DATA:
        return copy.deepcopy(data)
    keep = allowed_fields - FORBIDDEN_KEYS
    return {k: copy.deepcopy(v) for k, v in data.items() if k in keep}


def _sub(text: str, value: str, placeholder: str) -> str:
    if not value:
        return text
    return re.sub(rf"(?<!\w){re.escape(value)}(?!\w)", placeholder, text, flags=re.IGNORECASE)


def _scrub_person(text: str, p: InsuredProfile) -> str:
    out = _sub(text, f"{p.first_name} {p.last_name}", "[NAME]")
    out = _sub(out, p.first_name, "[NAME]")
    out = _sub(out, p.last_name, "[NAME]")
    out = _sub(out, p.insurance_number, "[VERSICHERTENNUMMER]")
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        out = _sub(out, p.birth_date.strftime(fmt), "[GEBURTSDATUM]")
    for street in (p.home_street, *p.previous_streets):
        out = _sub(out, street, "[ADRESSE]")
    return _sub(out, p.phone, "[TELEFON]")


def scrub_text(text: str, profile: InsuredProfile,
               related: Sequence[InsuredProfile] = ()) -> str:
    """Removes identifiers of the person and of related persons (family_relation)."""
    out = text
    for p in (profile, *related):
        out = _scrub_person(out, p)
    return _INSURANCE_NUMBER.sub("[VERSICHERTENNUMMER]", out)
