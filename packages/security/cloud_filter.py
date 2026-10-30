"""Removes identifying data before anything reaches a cloud model role (Spec 4.7)."""

import copy
import re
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


def scrub_text(text: str, profile: InsuredProfile) -> str:
    out = text
    out = _sub(out, f"{profile.first_name} {profile.last_name}", "[NAME]")
    out = _sub(out, profile.first_name, "[NAME]")
    out = _sub(out, profile.last_name, "[NAME]")
    out = _sub(out, profile.insurance_number, "[VERSICHERTENNUMMER]")
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        out = _sub(out, profile.birth_date.strftime(fmt), "[GEBURTSDATUM]")
    out = _sub(out, profile.phone, "[TELEFON]")
    return _INSURANCE_NUMBER.sub("[VERSICHERTENNUMMER]", out)
