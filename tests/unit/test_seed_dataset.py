import pytest

from infra.seed.dataset import build_dataset

pytestmark = pytest.mark.unit


def test_dataset_is_deterministic_and_has_demo_profiles():
    a, b = build_dataset(seed=42), build_dataset(seed=42)
    assert a == b
    ids = {p.id for p in a.persons}
    assert {"P001", "P002", "P003", "P004", "P005", "P006"} <= ids
    p001_2025 = [r for r in a.benefits if r.person_id == "P001" and r.date.year == 2025]
    assert len(p001_2025) >= 3
    assert not [r for r in a.benefits if r.person_id == "P002" and r.date.year == 2026]


def test_full_dataset_shape():
    ds = build_dataset()
    assert len(ds.persons) == 53 and len({p.insurance_number for p in ds.persons}) == 53
    assert sum(not p.has_car for p in ds.persons) >= 5
    assert any(r.relation == "mother" and r.person_id == "P005" and r.related_person_id == "P006"
               for r in ds.relations)
    assert {d.person_id for d in ds.documents if d.kind == "notice"} >= {"P003", "P004", "P007"}
    assert {c.region for c in ds.contact_points} >= {a.region for a in ds.addresses}
    assert all("FIKTIV" in d.content_text for d in ds.documents)


def test_notices_are_addressable_and_long_enough():
    ds = build_dataset()
    by_id = {d.id: d for d in ds.documents}
    assert by_id["D-P003-1"].person_id == "P003" and "N001" in by_id["D-P003-1"].title
    assert {d.metadata["notice_id"] for d in ds.documents if d.person_id == "P004"} == {
        "N002", "N003"}
    assert all(len(d.content_text) >= 600 for d in ds.documents)


def test_random_profiles_are_varied():
    ds = build_dataset()
    ages = [2026 - p.birth_date.year for p in ds.persons if p.scenario == "random"]
    assert min(ages) <= 25 and max(ages) >= 80
    assert any(a.kind == "work" for a in ds.addresses)
    assert any(r.relation in ("child", "mother", "father") for r in ds.relations
               if r.person_id not in ("P005", "P006"))
    assert any(p.phone is None or p.email is None for p in ds.persons)
    kinds = {(c.region, c.kind) for c in ds.contact_points}
    assert all((r, "pflegestuetzpunkt") in kinds and (r, "beratungsstelle") in kinds
               for r in {c.region for c in ds.contact_points})


def test_size_parameter_honoured():
    assert len(build_dataset(size=10).persons) == 10 + 3  # plus P101-P103
