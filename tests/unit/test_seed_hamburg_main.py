"""Main-repo Hamburg demo profiles: existing IDs stay stable, P101-P103 are appended."""

import pytest

from infra.seed.dataset import build_dataset

pytestmark = pytest.mark.unit

# (id, insurance_number) of P008-P050, taken before P101-P103 were added (RNG order check)
SNAPSHOT = [
    ("P008", "W482814893"), ("P009", "E098050097"), ("P010", "E421607337"),
    ("P011", "B883561595"), ("P012", "R367632016"), ("P013", "G564641708"),
    ("P014", "G185067165"), ("P015", "M496499091"), ("P016", "T242102499"),
    ("P017", "W467737826"), ("P018", "N657809134"), ("P019", "D474517123"),
    ("P020", "T496513709"), ("P021", "E773515850"), ("P022", "R451983273"),
    ("P023", "L438156149"), ("P024", "F451076226"), ("P025", "C605297516"),
    ("P026", "M151820377"), ("P027", "E573322141"), ("P028", "E962185188"),
    ("P029", "G719285654"), ("P030", "N144739473"), ("P031", "D253584143"),
    ("P032", "B109439690"), ("P033", "L245650609"), ("P034", "W130756263"),
    ("P035", "M420549329"), ("P036", "G191088398"), ("P037", "L863375243"),
    ("P038", "B892687056"), ("P039", "L785445877"), ("P040", "N700217659"),
    ("P041", "C104754121"), ("P042", "L547935646"), ("P043", "N680589113"),
    ("P044", "E888993756"), ("P045", "T596969155"), ("P046", "D536729466"),
    ("P047", "T269731121"), ("P048", "R658271091"), ("P049", "M383206038"),
    ("P050", "B999347687"),
]


def test_existing_ids_unchanged_and_new_profiles_present():
    ds = build_dataset()
    assert [p.id for p in ds.persons[:7]] == [f"P00{i}" for i in range(1, 8)]
    assert ds.persons[7].id == "P008" and {"P101", "P102", "P103"} <= {p.id for p in ds.persons}
    assert next(p for p in ds.persons if p.id == "P101").has_car is True


def test_generated_profiles_identical_to_before():
    got = [(p.id, p.insurance_number) for p in build_dataset().persons if "P008" <= p.id <= "P050"]
    assert got == SNAPSHOT


def test_hamburg_addresses_and_treatments_match_package_seed():
    from appointments.seed_hamburg import CONTACTS, DEMO_PERSONS, PRACTICES

    ds = build_dataset()
    by_id = {a.id: a for a in ds.addresses}
    for d in DEMO_PERSONS:
        for kind in ("home", "work"):
            loc = d[kind]
            addr = by_id.get(f"A-{d['id']}-{kind}")
            if loc is None:
                assert addr is None
                continue
            assert (addr.street, addr.postal_code, addr.city, addr.region, addr.valid_to) == (
                loc["street"], loc["postal_code"], "Hamburg", "Hamburg", None)
        p = next(x for x in ds.persons if x.id == d["id"])
        assert (p.insurance_number, p.has_car, p.scenario) == (
            d["insurance_number"], d["has_car"], d["scenario"])
    names = {p.id: p.name for p in PRACTICES}
    got = {(t.provider_name, t.date) for t in ds.treatments if t.person_id == "P102"}
    assert {(names[c.practice_id], c.last_visit) for c in CONTACTS} <= got
    assert len({t.id for t in ds.treatments}) == len(ds.treatments)
    assert len(ds.persons) == 53
