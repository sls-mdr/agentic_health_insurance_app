"""Deterministic fictional seed dataset. All data is invented for training purposes."""

import random
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True)
class Person:
    id: str
    first_name: str
    last_name: str
    birth_date: date
    insurance_number: str
    phone: str
    email: str | None
    has_car: bool
    care_level: int | None
    scenario: str


@dataclass(frozen=True)
class Relation:
    person_id: str
    related_person_id: str
    relation: str


@dataclass(frozen=True)
class Address:
    id: str
    person_id: str
    kind: str  # home | work
    street: str
    postal_code: str
    city: str
    region: str
    valid_from: date
    valid_to: date | None = None


@dataclass(frozen=True)
class Treatment:
    id: str
    person_id: str
    date: date
    provider_name: str
    provider_type: str
    description: str


@dataclass(frozen=True)
class Diagnosis:
    id: str
    treatment_id: str
    icd10_code: str
    label: str


@dataclass(frozen=True)
class BenefitRecord:
    id: str
    person_id: str
    treatment_id: str | None
    date: date
    category: str
    description: str
    amount_eur: Decimal
    provider_name: str


@dataclass(frozen=True)
class Document:
    id: str
    person_id: str
    kind: str
    title: str
    content_text: str
    source: str
    metadata: dict[str, Any]
    created_at: datetime


@dataclass(frozen=True)
class ContactPoint:
    id: str
    name: str
    kind: str
    region: str
    postal_code_prefix: str
    phone: str
    url: str


@dataclass
class Dataset:
    persons: list[Person] = field(default_factory=list)
    relations: list[Relation] = field(default_factory=list)
    addresses: list[Address] = field(default_factory=list)
    treatments: list[Treatment] = field(default_factory=list)
    diagnoses: list[Diagnosis] = field(default_factory=list)
    benefits: list[BenefitRecord] = field(default_factory=list)
    documents: list[Document] = field(default_factory=list)
    contact_points: list[ContactPoint] = field(default_factory=list)


# (category, description, provider_type, provider, amount range, optional diagnosis)
_BENEFIT_TEMPLATES: list[tuple[str, str, str, str, tuple[int, int], tuple[str, str] | None]] = [
    ("Arztbesuch", "Hausärztliche Untersuchung", "Hausarztpraxis",
     "Praxis Dr. Sonnenberg", (40, 90), ("J06.9", "Akute Infektion der oberen Atemwege")),
    ("Arztbesuch", "Orthopädische Untersuchung", "Facharztpraxis",
     "Orthopädie am Lindenplatz", (60, 140), ("M54.5", "Kreuzschmerz")),
    ("Arzneimittel", "Rezeptpflichtiges Medikament", "Apotheke",
     "Löwen-Apotheke", (10, 80), None),
    ("Physiotherapie", "Krankengymnastik, 6 Einheiten", "Heilmittelpraxis",
     "Physio Bewegungsraum", (150, 260), ("M54.5", "Kreuzschmerz")),
    ("Zahnarzt", "Zahnärztliche Kontrolle und Zahnreinigung", "Zahnarztpraxis",
     "Zahnarztpraxis Weißgold", (50, 120), ("K03.6", "Zahnbeläge")),
    ("Vorsorge", "Gesundheits-Check-up", "Hausarztpraxis",
     "Praxis Dr. Sonnenberg", (30, 60), None),
    ("Labor", "Blutuntersuchung", "Labor", "Labor Mitte", (20, 70),
     ("E78.0", "Erhöhte Cholesterinwerte")),
]


def _benefits_for(
    person_id: str, years: list[int], per_year: int, rng: random.Random, ds: Dataset
) -> None:
    for year in years:
        for _ in range(per_year):
            category, description, ptype, provider, (lo, hi), diag = rng.choice(
                _BENEFIT_TEMPLATES
            )
            last_month = 10 if year == 2026 else 12  # no future records (demo date 2026-10-30)
            day = date(year, rng.randint(1, last_month), rng.randint(1, 28))
            n = len(ds.treatments) + 1
            treatment_id = f"T{n:05d}"
            ds.treatments.append(Treatment(treatment_id, person_id, day, provider, ptype,
                                           description))
            if diag is not None:
                ds.diagnoses.append(
                    Diagnosis(f"DG{len(ds.diagnoses) + 1:05d}", treatment_id, diag[0], diag[1])
                )
            amount = Decimal(rng.randint(lo * 100, hi * 100)) / Decimal(100)
            ds.benefits.append(BenefitRecord(f"B{len(ds.benefits) + 1:05d}", person_id,
                                             treatment_id, day, category, description,
                                             amount, provider))


# id, first, last, birth_date, insurance_number, has_car, care_level, scenario, home
_DEMO_PROFILES = [
    ("P001", "Max", "Beispiel", date(1980, 4, 12), "M123456789", True, None,
     "benefits_standard", ("Lindenstraße 4", "10115", "Berlin", "Berlin")),
    ("P002", "Lena", "Probe", date(1992, 9, 3), "B987654321", True, None,
     "benefits_empty_2026", ("Hafenweg 17", "20457", "Hamburg", "Hamburg")),
    ("P003", "Jonas", "Testmann", date(1975, 1, 22), "J555000111", True, None,
     "notice_clear", ("Marienplatz 9", "80331", "München", "Bayern")),
    ("P004", "Sabine", "Vorlage", date(1968, 11, 30), "S444000222", False, None,
     "notice_missing_remedy", ("Domstraße 2", "50667", "Köln", "Nordrhein-Westfalen")),
    ("P005", "Erika", "Muster", date(1966, 6, 15), "A123456789", False, None,
     "care_relative", ("Gartenstraße 21", "04109", "Leipzig", "Sachsen")),
    ("P006", "Hildegard", "Muster", date(1941, 2, 8), "H222333444", False, 2,
     "care_self", ("Gartenstraße 21", "04109", "Leipzig", "Sachsen")),
]


def build_dataset(seed: int = 42, size: int = 50) -> Dataset:
    """Build the fictional dataset. Pure and deterministic for a given seed.

    M0 builds only the fixed demo profiles; `size` is honoured from M1 on.
    """
    rng = random.Random(seed)
    ds = Dataset()

    for pid, first, last, birth, number, has_car, care, scenario, home in _DEMO_PROFILES:
        ds.persons.append(Person(pid, first, last, birth, number,
                                 f"0151 {rng.randint(1000000, 9999999)}",
                                 f"{first.lower()}.{last.lower()}@example.org",
                                 has_car, care, scenario))
        street, postal, city, region = home
        ds.addresses.append(Address(f"A-{pid}-home", pid, "home", street, postal, city, region,
                                    date(2015, 1, 1)))

    _benefits_for("P001", [2024, 2025, 2026], 5, rng, ds)
    _benefits_for("P002", [2024], 4, rng, ds)
    return ds


async def load_dataset(session: "AsyncSession", ds: Dataset) -> None:
    """Insert the dataset in FK order. The caller commits."""
    from data_access import models as m

    session.add_all([m.InsuredPerson(**vars(p)) for p in ds.persons])
    await session.flush()
    session.add_all([m.FamilyRelation(**vars(r)) for r in ds.relations])
    session.add_all([m.Address(**vars(a)) for a in ds.addresses])
    session.add_all([m.ContactPoint(**vars(c)) for c in ds.contact_points])
    session.add_all([m.Treatment(**vars(t)) for t in ds.treatments])
    await session.flush()
    session.add_all([m.Diagnosis(**vars(d)) for d in ds.diagnoses])
    session.add_all([m.BenefitRecord(**vars(b)) for b in ds.benefits])
    session.add_all([
        m.Document(id=d.id, person_id=d.person_id, kind=d.kind, title=d.title,
                   content_text=d.content_text, source=d.source, metadata_=d.metadata,
                   created_at=d.created_at)
        for d in ds.documents
    ])
    await session.flush()
