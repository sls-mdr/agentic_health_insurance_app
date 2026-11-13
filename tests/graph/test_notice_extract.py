import pytest

from domain.notice import NoticeContent
from domain.texts import t
from tests.graph.conftest import notice_content, script_notice_rag

pytestmark = pytest.mark.graph


async def test_asks_for_document_when_none_selected(notice_env):
    out = await notice_env.run("Kannst du mir meinen Bescheid erklären?", document_id=None)
    assert out["answer"] == t("notice.select_document")


async def test_extraction_leads_to_data_review(notice_env):
    notice_env.script_extract(notice_content())
    out = await notice_env.run("Bitte erkläre den Bescheid", document_id="D-P003-1")
    assert out["pending"]["kind"] == "data_review"
    assert out["pending"]["data"]["fields"]["dispatch_date"] == "2026-10-12"
    assert "notice.content.extracted" in notice_env.event_types()
    assert "tool.execution.completed" in notice_env.event_types()
    sent = notice_env.fakes[next(iter(notice_env.fakes))].calls[-1]
    assert "<document>" in str(sent[-1].content)


async def test_non_notice_document_stops_flow(notice_env):
    notice_env.script_extract(NoticeContent(is_notice=False, subject=None, issuer=None,
                                            decision=None, reasoning=None, notice_date=None,
                                            dispatch_date=None, received_date=None,
                                            legal_remedy_text=None,
                                            legal_remedy_status="unclear"))
    out = await notice_env.run("Erkläre das", document_id="D-P003-1")
    assert out["answer"] == t("notice.not_a_notice") and out["pending"] is None


async def test_corrections_applied(notice_env_in_review):
    script_notice_rag(notice_env_in_review)
    out = await notice_env_in_review.resume_with("approve",
                                                 corrections={"received_date": "2026-10-16"})
    assert out["notice"]["confirmed"]["received_date"] == "2026-10-16"
    assert "notice.data.confirmed" in notice_env_in_review.event_types()
    confirmed = next(e for e in notice_env_in_review.events()
                     if e.event_type == "notice.data.confirmed")
    assert confirmed.payload["corrected_fields"] == ["received_date"]
    assert "2026" not in str(confirmed.payload)


async def test_review_rejected(notice_env_in_review):
    out = await notice_env_in_review.resume_with("reject")
    assert out["answer"] == t("notice.review_rejected")


async def test_other_persons_document_not_found(notice_env):
    out = await notice_env.run("Erkläre den Bescheid", document_id="D-P004-1")
    assert out["answer"] == t("notice.not_found") and out["pending"] is None
    assert notice_env.model_calls() == 2  # safety + route only, no extraction call
