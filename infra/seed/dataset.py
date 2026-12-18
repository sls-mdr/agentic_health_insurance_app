"""Deterministic fictional seed dataset. All data is invented for training purposes."""

import random
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any

from faker import Faker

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
    gender_entry: str = "keine Angabe"
    insurance_status: str = "pflichtversichert"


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
    ("P007", "Peter", "Beispielhaft", date(1959, 3, 3), "K777000333", True, None,
     "notice_partial", ("Königstraße 12", "70173", "Stuttgart", "Baden-Württemberg")),
]

_GENDER_ENTRIES = {"P001": "männlich", "P005": "weiblich"}

NOTICES_DIR = Path(__file__).parent / "notices"
# notice id, owner, file, title, notice date, remedy status (for documentation and tests)
_NOTICES = [
    ("N001", "P003", "N001_hilfsmittel_ablehnung.md",
     "Bescheid Hilfsmittel: Ablehnung Rollator (N001)", date(2026, 10, 12), "present"),
    ("N002", "P004", "N002_fahrtkosten_ohne_belehrung.md",
     "Bescheid Fahrkosten: Ablehnung (N002)", date(2026, 9, 2), "missing"),
    ("N003", "P004", "N003_krankengeld_unklar.md",
     "Bescheid Krankengeld: Ende des Anspruchs (N003)", date(2026, 10, 6), "unclear"),
    ("N004", "P007", "N004_reha_teilablehnung.md",
     "Bescheid Rehabilitation: Teilablehnung (N004)", date(2026, 10, 20), "present"),
]

# city, postal code, region (Bundesland) for generated profiles
_CITIES = [
    ("Berlin", "10", "Berlin"), ("Hamburg", "20", "Hamburg"), ("München", "80", "Bayern"),
    ("Nürnberg", "90", "Bayern"), ("Köln", "50", "Nordrhein-Westfalen"),
    ("Dortmund", "44", "Nordrhein-Westfalen"), ("Leipzig", "04", "Sachsen"),
    ("Dresden", "01", "Sachsen"), ("Stuttgart", "70", "Baden-Württemberg"),
    ("Hannover", "30", "Niedersachsen"), ("Mainz", "55", "Rheinland-Pfalz"),
]
_WORKPLACES = ["Rathaus", "Klinikum", "Logistikzentrum", "Gymnasium", "Bürogebäude Nord"]


def _insurance_number(rng: random.Random, used: set[str]) -> str:
    while True:
        number = rng.choice("BCDEFGLMNRTW") + "".join(str(rng.randint(0, 9)) for _ in range(9))
        if number not in used:
            used.add(number)
            return number


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().translate(str.maketrans("äöüß", "aous")))


def _random_profiles(ds: Dataset, count: int, rng: random.Random, fake: Faker) -> None:
    used = {p.insurance_number for p in ds.persons}
    n = len(ds.persons)
    household: tuple[str, str, Address] | None = None  # (parent id, last name, home)
    for i in range(count):
        pid = f"P{n + i + 1:03d}"
        city, prefix, region = _CITIES[i % len(_CITIES)]
        child_of = household if household and rng.random() < 0.5 else None
        if child_of:
            parent_id, last, home_src = child_of
            age = rng.randint(18, 30)
        else:
            last = fake.last_name()
            # guarantee both age extremes, then a broad spread
            age = 19 if i == 0 else 88 if i == 1 else rng.randint(18, 90)
        birth = date(2026 - age, rng.randint(1, 12), rng.randint(1, 28))
        has_car = rng.random() < 0.6 and i % 7 != 0  # every 7th has no car at least
        ds.persons.append(Person(
            pid, fake.first_name(), last, birth, _insurance_number(rng, used),
            None if i % 9 == 4 else f"0170 {rng.randint(1000000, 9999999)}",
            None if i % 6 == 3 else f"{_slug(last)}{i}@example.org",
            has_car, rng.choice([None, None, None, 1, 2, 3]) if age >= 70 else None, "random"))
        if child_of:
            home = Address(f"A-{pid}-home", pid, "home", home_src.street,
                           home_src.postal_code, home_src.city, home_src.region,
                           date(2015, 1, 1))
            ds.relations.append(Relation(pid, parent_id, "mother" if i % 2 else "father"))
            ds.relations.append(Relation(parent_id, pid, "child"))
            household = None
        else:
            home = Address(f"A-{pid}-home", pid, "home", fake.street_address(),
                           f"{prefix}{rng.randint(100, 999)}", city, region,
                           date(rng.randint(2000, 2024), 1, 1))
            if age >= 40:
                household = (pid, last, home)
        ds.addresses.append(home)
        if age < 67 and rng.random() < 0.7:
            ds.addresses.append(Address(f"A-{pid}-work", pid, "work",
                                        rng.choice(_WORKPLACES), home.postal_code, home.city,
                                        home.region, date(2020, 1, 1)))
        for _ in range(rng.randint(0, 30)):
            _benefits_for(pid, [rng.choice([2024, 2025, 2026])], 1, rng, ds)


_PROVIDER_TYPES = {"general_practice": "Hausarztpraxis", "orthopedics": "Facharztpraxis"}


def _hamburg_demo_profiles(ds: Dataset) -> None:
    """P101-P103 (appointment demo). Appended after the random profiles: no RNG use."""
    from appointments.seed_hamburg import CONTACTS, DEMO_PERSONS, PRACTICES

    for d in DEMO_PERSONS:
        ds.persons.append(Person(
            d["id"], d["first_name"], d["last_name"], d["birth_date"], d["insurance_number"],
            d["phone"], d["email"], d["has_car"], d["care_level"], d["scenario"],
            d["gender_entry"], d["insurance_status"]))
        for kind in ("home", "work"):
            loc = d[kind]
            if loc is not None:
                ds.addresses.append(Address(
                    f"A-{d['id']}-{kind}", d["id"], kind, loc["street"], loc["postal_code"],
                    "Hamburg", "Hamburg", date(2015, 1, 1)))
    practices = {p.id: p for p in PRACTICES}
    for c in CONTACTS:
        practice = practices[c.practice_id]
        ds.treatments.append(Treatment(
            f"T{len(ds.treatments) + 1:05d}", c.person_id, c.last_visit, practice.name,
            _PROVIDER_TYPES.get(practice.specialty, "Facharztpraxis"),
            "Ärztliche Untersuchung"))


def _notices(ds: Dataset) -> None:
    counters: dict[str, int] = {}
    for notice_id, owner, filename, title, notice_date, remedy in _NOTICES:
        counters[owner] = counters.get(owner, 0) + 1
        text = (NOTICES_DIR / filename).read_text(encoding="utf-8")
        ds.documents.append(Document(
            f"D-{owner}-{counters[owner]}", owner, "notice", title, text, "seed",
            {"notice_id": notice_id, "notice_date": notice_date.isoformat(),
             "legal_remedy_status": remedy},
            datetime(notice_date.year, notice_date.month, notice_date.day, 9, 0)))


def _contact_points(ds: Dataset) -> None:
    regions = sorted({a.region for a in ds.addresses})
    for i, region in enumerate(regions):
        slug = _slug(region)
        prefix = next(a.postal_code[:2] for a in ds.addresses if a.region == region)
        ds.contact_points.append(ContactPoint(
            f"CP-{slug}-psp", f"Pflegestützpunkt {region} (fiktiv)", "pflegestuetzpunkt",
            region, prefix, f"0800 000 0{100 + 2 * i:03d}", f"https://example.org/psp/{slug}"))
        ds.contact_points.append(ContactPoint(
            f"CP-{slug}-bs", f"Pflegeberatung der Musterkasse {region} (fiktiv)",
            "beratungsstelle", region, prefix, f"0800 000 0{101 + 2 * i:03d}",
            f"https://example.org/beratung/{slug}"))


def build_dataset(seed: int = 42, size: int = 50) -> Dataset:
    """Build the fictional dataset. Pure and deterministic for a given seed.

    The fixed demo profiles P001–P007 always exist; the rest up to `size` are generated.
    P101–P103 (Hamburg appointment demo) are appended afterwards, so existing IDs stay stable.
    """
    rng = random.Random(seed)
    fake = Faker("de_DE")
    fake.seed_instance(seed)
    ds = Dataset()

    for pid, first, last, birth, number, has_car, care, scenario, home in _DEMO_PROFILES:
        ds.persons.append(Person(pid, first, last, birth, number,
                                 f"0151 {rng.randint(1000000, 9999999)}",
                                 f"{first.lower()}.{last.lower()}@example.org",
                                 has_car, care, scenario,
                                 _GENDER_ENTRIES.get(pid, "keine Angabe")))
        street, postal, city, region = home
        ds.addresses.append(Address(f"A-{pid}-home", pid, "home", street, postal, city, region,
                                    date(2015, 1, 1)))
    ds.relations.append(Relation("P005", "P006", "mother"))
    ds.relations.append(Relation("P006", "P005", "child"))

    _benefits_for("P001", [2024, 2025, 2026], 5, rng, ds)
    _benefits_for("P002", [2024], 4, rng, ds)
    for pid in ("P003", "P004", "P005", "P007"):
        _benefits_for(pid, [2025, 2026], 2, rng, ds)
    _benefits_for("P006", [2025, 2026], 4, rng, ds)

    _random_profiles(ds, max(0, size - len(ds.persons)), rng, fake)
    _hamburg_demo_profiles(ds)
    _notices(ds)
    _contact_points(ds)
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
