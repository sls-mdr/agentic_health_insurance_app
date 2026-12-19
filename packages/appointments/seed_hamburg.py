"""Fictional Hamburg seed data: practices, demo persons, contacts, facts.

All names are invented; streets and stops are real, coordinates approximate.
"""

from datetime import UTC, date, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from appointments.models import GeoPoint, Lang, Practice, PracticeContact


def _p(
    id_: str,
    name: str,
    specialty: str,
    street: str,
    plz: str,
    district: str,
    stop: str,
    lat: float,
    lon: float,
    languages: tuple[Lang, ...] = ("de",),
    accessible: bool = True,
) -> Practice:
    return Practice(
        id=id_,
        name=name,
        specialty=specialty,
        street=street,
        postal_code=plz,
        district=district,
        stop=stop,
        location=GeoPoint(lat=lat, lon=lon),
        languages=list(languages),
        accessible=accessible,
    )


GP, ORT, DER, ENT, EYE, GYN = (
    "general_practice",
    "orthopedics",
    "dermatology",
    "ent",
    "ophthalmology",
    "gynecology",
)

PRACTICES: list[Practice] = [
    _p(
        "PR-GP-01",
        "Hausarztpraxis am Isebekkanal",
        GP,
        "Osterstraße 58",
        "20259",
        "Eimsbüttel",
        "Osterstraße",
        53.5737,
        9.9528,
        ("de", "en"),
    ),
    _p(
        "PR-GP-02",
        "Hausarztpraxis Elbblick",
        GP,
        "Überseeallee 12",
        "20457",
        "HafenCity",
        "Überseequartier",
        53.5420,
        10.0000,
        ("de", "en"),
    ),
    _p(
        "PR-GP-03",
        "Praxis am Wandsbeker Markt",
        GP,
        "Wandsbeker Marktstraße 30",
        "22041",
        "Wandsbek",
        "Wandsbek Markt",
        53.5715,
        10.0700,
    ),
    _p(
        "PR-GP-04",
        "Hausarztpraxis Ottenser Gärten",
        GP,
        "Max-Brauer-Allee 10",
        "22765",
        "Altona",
        "Altona",
        53.5535,
        9.9365,
        ("de", "en"),
    ),
    _p(
        "PR-GP-05",
        "Hausarztpraxis Osterbek",
        GP,
        "Hamburger Straße 40",
        "22083",
        "Barmbek",
        "Mundsburg",
        53.5718,
        10.0235,
    ),
    _p(
        "PR-GP-06",
        "Praxis am Mühlenkamp",
        GP,
        "Mühlenkamp 22",
        "22303",
        "Winterhude",
        "Mühlenkamp",
        53.5880,
        10.0050,
    ),
    _p(
        "PR-GP-07",
        "Hausarztpraxis Eppendorfer Park",
        GP,
        "Eppendorfer Landstraße 70",
        "20249",
        "Eppendorf",
        "Kellinghusenstraße",
        53.5905,
        9.9890,
    ),
    _p(
        "PR-GP-08",
        "Hausärzte Lange Reihe",
        GP,
        "Lange Reihe 45",
        "20099",
        "St. Georg",
        "Lange Reihe",
        53.5570,
        10.0120,
        accessible=False,
    ),
    _p(
        "PR-GP-09",
        "Hausarztpraxis Harburger Ring",
        GP,
        "Harburger Rathausstraße 20",
        "21073",
        "Harburg",
        "Harburg Rathaus",
        53.4600,
        9.9830,
    ),
    _p(
        "PR-GP-10",
        "Hausarztpraxis Bergedorfer Tor",
        GP,
        "Alte Holstenstraße 30",
        "21029",
        "Bergedorf",
        "Bergedorf",
        53.4890,
        10.2080,
    ),
    _p(
        "PR-ORT-01",
        "Orthopädie am Grindelhof",
        ORT,
        "Hallerstraße 40",
        "20146",
        "Rotherbaum",
        "Hallerstraße",
        53.5660,
        9.9870,
    ),
    _p(
        "PR-ORT-02",
        "Orthopädie Lorenzen & Kollegen",
        ORT,
        "Ottenser Hauptstraße 24",
        "22765",
        "Ottensen",
        "Spritzenplatz",
        53.553,
        9.933,
    ),
    _p(
        "PR-DER-01",
        "Hautarztpraxis Dr. Ahlmann",
        DER,
        "Fruchtallee 10",
        "20259",
        "Eimsbüttel",
        "Schlump",
        53.5683,
        9.967,
    ),
    _p(
        "PR-DER-02",
        "Hautarztpraxis Kowalczyk & Brandes",
        DER,
        "Fuhlsbüttler Straße 10",
        "22307",
        "Barmbek",
        "Barmbek",
        53.587,
        10.044,
    ),
    _p(
        "PR-ENT-01",
        "HNO Sörensen & Lindqvist",
        ENT,
        "Große Bergstraße 160",
        "22767",
        "Altona",
        "Altona",
        53.5515,
        9.934,
    ),
    _p(
        "PR-ENT-02",
        "HNO-Praxis Dr. Hartwig",
        ENT,
        "Wandsbeker Chaussee 100",
        "22089",
        "Wandsbek",
        "Wandsbeker Chaussee",
        53.566,
        10.058,
    ),
    _p(
        "PR-EYE-01",
        "Augenpraxis Thorsen & Kruse",
        EYE,
        "Hoheluftchaussee 70",
        "20253",
        "Hoheluft",
        "Hoheluftbrücke",
        53.5835,
        9.984,
    ),
    _p(
        "PR-EYE-02",
        "Augenzentrum Kaspersen",
        EYE,
        "Neue Straße 40",
        "21073",
        "Harburg",
        "Harburg Rathaus",
        53.4605,
        9.98,
    ),
    _p(
        "PR-GYN-01",
        "Frauenarztpraxis Dorotheenstraße",
        GYN,
        "Dorotheenstraße 80",
        "22301",
        "Winterhude",
        "Dorotheenstraße",
        53.5885,
        10.0000,
    ),
    _p(
        "PR-GYN-02",
        "Frauenarztpraxis St. Pauli",
        GYN,
        "Reeperbahn 100",
        "20359",
        "St. Pauli",
        "St. Pauli",
        53.5495,
        9.9600,
        ("de", "en"),
    ),
]

DEMO_PERSONS: list[dict] = [
    {
        "id": "P101",
        "first_name": "Lena",
        "last_name": "Brandt",
        "birth_date": date(1988, 4, 12),
        "insurance_number": "L101202301",
        "phone": "040 5550101",
        "email": "lena.brandt@example.org",
        "has_car": True,
        "care_level": None,
        "scenario": "appointment_learns_no_car",
        "gender_entry": "weiblich",
        "insurance_status": "pflichtversichert",
        "home": {
            "street": "Methfesselstraße 20",
            "postal_code": "20257",
            "district": "Eimsbüttel",
            "lat": 53.5755,
            "lon": 9.9510,
        },
        "work": {
            "street": "Am Kaiserkai 30",
            "postal_code": "20457",
            "district": "HafenCity",
            "lat": 53.5413,
            "lon": 9.9945,
        },
    },
    {
        "id": "P102",
        "first_name": "Jonas",
        "last_name": "Petersen",
        "birth_date": date(1975, 9, 3),
        "insurance_number": "J102202302",
        "phone": "040 5550102",
        "email": "jonas.petersen@example.org",
        "has_car": True,
        "care_level": None,
        "scenario": "appointment_known_practices",
        "gender_entry": "männlich",
        "insurance_status": "pflichtversichert",
        "home": {
            "street": "Wandsbeker Zollstraße 50",
            "postal_code": "22041",
            "district": "Wandsbek",
            "lat": 53.5730,
            "lon": 10.0640,
        },
        "work": None,
    },
    {
        "id": "P103",
        "first_name": "Emma",
        "last_name": "Clarke",
        "birth_date": date(1995, 1, 25),
        "insurance_number": "E103202303",
        "phone": "040 5550103",
        "email": "emma.clarke@example.org",
        "has_car": False,
        "care_level": None,
        "scenario": "appointment_english",
        "gender_entry": "weiblich",
        "insurance_status": "pflichtversichert",
        "home": {
            "street": "Bahrenfelder Straße 30",
            "postal_code": "22765",
            "district": "Altona",
            "lat": 53.5555,
            "lon": 9.9300,
        },
        "work": {
            "street": "Ottenser Hauptstraße 20",
            "postal_code": "22765",
            "district": "Ottensen",
            "lat": 53.5520,
            "lon": 9.9300,
        },
    },
]

CONTACTS: list[PracticeContact] = [
    PracticeContact(person_id="P102", practice_id="PR-GP-03", last_visit=date(2026, 8, 14)),
    PracticeContact(person_id="P102", practice_id="PR-ORT-02", last_visit=date(2026, 5, 6)),
]

FACTS: list[tuple[str, str, str]] = [
    ("P102", "preferred_time_of_day", "morning"),
    ("P103", "preferred_language", "en"),
]


async def seed_appointments(session: AsyncSession, *, person_rows: bool) -> None:
    """Insert practices, locations, contacts and seed facts into an empty schema.

    Only adds rows to ``session``; the caller commits. ``person_rows=True`` also writes
    the ``person`` shell table (standalone use). Not an upsert: run once per schema.
    """
    from appointments.tables import (
        person,
        person_location,
        practice,
        practice_contact,
        profile_fact,
    )

    await session.execute(
        practice.insert(),
        [
            {
                "id": p.id,
                "name": p.name,
                "specialty": p.specialty,
                "street": p.street,
                "postal_code": p.postal_code,
                "district": p.district,
                "stop": p.stop,
                "lat": p.location.lat,
                "lon": p.location.lon,
                "languages": list(p.languages),
                "accessible": p.accessible,
            }
            for p in PRACTICES
        ],
    )
    if person_rows:
        await session.execute(
            person.insert(),
            [
                {
                    "id": d["id"],
                    "display_name": f"{d['first_name']} {d['last_name']}",
                    "has_car": d["has_car"],
                    "insurance_number": d["insurance_number"],
                }
                for d in DEMO_PERSONS
            ],
        )
    locations = []
    for d in DEMO_PERSONS:
        for kind in ("home", "work"):
            loc = d[kind]
            if loc is None:
                continue
            locations.append(
                {
                    "person_id": d["id"],
                    "kind": kind,
                    "label": loc["district"],
                    "street": loc["street"],
                    "postal_code": loc["postal_code"],
                    "district": loc["district"],
                    "lat": loc["lat"],
                    "lon": loc["lon"],
                    "address_ref": f"A-{d['id']}-{kind}",
                    "valid_from": date(2015, 1, 1),
                }
            )
    await session.execute(person_location.insert(), locations)
    await session.execute(
        practice_contact.insert(),
        [
            {"person_id": c.person_id, "practice_id": c.practice_id, "last_visit": c.last_visit}
            for c in CONTACTS
        ],
    )
    await session.execute(
        profile_fact.insert(),
        [
            {
                "id": f"PF-seed-{pid}-{key}",
                "person_id": pid,
                "key": key,
                "value": value,
                "source": "master_data",
                "conversation_id": None,
                "valid_from": datetime(2015, 1, 1, tzinfo=UTC),
                "valid_to": None,
                "idempotency_key": f"seed:{pid}:{key}",
            }
            for pid, key, value in FACTS
        ],
    )
