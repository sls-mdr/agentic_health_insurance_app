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
