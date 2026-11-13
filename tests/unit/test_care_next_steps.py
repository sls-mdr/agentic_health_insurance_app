import pytest

from domain.care import CareSlots, derive_next_steps

pytestmark = pytest.mark.unit


def keys(**kw) -> list[str]:
    return [s.key for s in derive_next_steps(CareSlots(**kw))]


def test_minimal_steps():
    assert keys(care_role="self", support_need="x", has_care_level=True) == ["pflegeberatung"]


def test_relative_without_level_high_burden():
    assert keys(care_role="relative", support_need="x", acute_burden="high") == [
        "pflegeberatung", "pflegegrad_beantragen", "rolle_klaeren", "entlastung"]


def test_entlastungsbetrag_at_home():
    assert "entlastungsbetrag" in keys(care_role="self", support_need="x", has_care_level=True,
                                       living_situation="lebt allein zu Hause")


def test_steps_have_texts_and_refs():
    step = derive_next_steps(CareSlots(care_role="self", has_care_level=True))[0]
    assert step.title == "Kostenlose Pflegeberatung nutzen" and step.legal_ref == "§ 7a SGB XI"
    assert step.detail
