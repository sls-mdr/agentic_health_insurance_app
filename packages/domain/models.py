from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class ProfileSummary(BaseModel):
    id: str
    display_name: str
    scenario: str


class InsuredProfile(BaseModel):
    id: str
    first_name: str
    last_name: str
    birth_date: date
    insurance_number: str
    phone: str
    has_car: bool
    care_level: int | None
    home_postal_code: str
    home_city: str
    region: str
    home_street: str = ""
    previous_streets: list[str] = []  # ended home addresses, still masked for cloud roles


class BenefitItem(BaseModel):
    date: date
    category: str
    description: str
    provider_name: str
    amount_eur: Decimal
    icd10_codes: list[str]
    diagnosis_labels: list[str]


class DocumentSummary(BaseModel):
    id: str
    kind: Literal["notice", "objection_draft"]
    title: str
    created_at: datetime
    source: Literal["seed", "upload", "generated"]
