from datetime import date

import pytest

from data_access import BenefitRepository, ProfileRepository
from infra.seed.dataset import build_dataset

pytestmark = pytest.mark.integration


async def test_benefit_history_filters_period(session):
    rows = await BenefitRepository(session).get_history("P001", date(2025, 1, 1),
                                                        date(2025, 12, 31))
    assert rows and all(date(2025, 1, 1) <= r.date <= date(2025, 12, 31) for r in rows)
    assert rows == sorted(rows, key=lambda r: r.date)


async def test_benefit_history_only_own_person(session):
    rows = await BenefitRepository(session).get_history("P002", None, None)
    expected = [b for b in build_dataset().benefits if b.person_id == "P002"]
    assert rows and all(r.provider_name for r in rows)
    assert len(rows) == len(expected)


async def test_profile_get_includes_home_region(session):
    profile = await ProfileRepository(session).get("P005")
    assert profile is not None and profile.region == "Sachsen"
    assert await ProfileRepository(session).get("P999") is None
