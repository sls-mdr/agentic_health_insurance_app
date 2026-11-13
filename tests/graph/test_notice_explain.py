import re

import pytest

from domain.texts import t
from model_gateway import ModelRole

pytestmark = pytest.mark.graph


async def test_explanation_has_sections_sources_and_exact_deadline(notice_env_confirmed):
    out = await notice_env_confirmed.continue_after_review()
    assert all(h in out["answer"] for h in ("### Entscheidung", "### Begründung",
                                            "### Nächste Schritte", "### Frist"))
    assert "07.04.2026" in out["answer"] and out["sources"]
    dl = next(r for r in out["tool_results"] if r["tool_name"] == "calculate_deadline")
    assert dl["facts"]["steps"]
    assert t("disclaimer.legal") in out["answer"] and t("notice.offer_objection") in out["answer"]
    assert out["notice"]["stage"] == "explained" and out["awaiting_input"]
    assert "deadline.calculated" in notice_env_confirmed.event_types()


async def test_unclear_remedy_never_shows_a_date(notice_env_confirmed_unclear):
    out = await notice_env_confirmed_unclear.continue_after_review()
    assert not re.search(r"\d{2}\.\d{2}\.\d{4}", out["answer"].split("### Frist")[1])


async def test_model_written_deadline_is_replaced(notice_env_confirmed_model_lies):
    out = await notice_env_confirmed_model_lies.continue_after_review()
    assert "01.01.2030" not in out["answer"] and out["answer"].count("### Frist") == 1


async def test_received_date_correction_changes_deadline(notice_env_confirmed):
    out = await notice_env_confirmed.continue_after_review(
        corrections={"received_date": "2026-03-03"})
    assert "07.04.2026" in out["answer"]  # Good Friday → Easter Monday → Tuesday


async def test_only_private_role_used(notice_env_confirmed):
    await notice_env_confirmed.continue_after_review()
    assert set(notice_env_confirmed.calls_by_role()) == {ModelRole.PRIVATE_DATA}
