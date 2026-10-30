from datetime import date

import pytest

from domain import InsuredProfile
from domain.deadlines import DeadlineResult
from domain.notice import render_objection_draft
from rag.models import Source

pytestmark = pytest.mark.unit


@pytest.fixture
def profile_p003() -> InsuredProfile:
    return InsuredProfile(id="P003", first_name="Jonas", last_name="Testmann",
                          birth_date=date(1975, 1, 22), insurance_number="J555000111",
                          phone="0151 1", has_car=True, care_level=None,
                          home_postal_code="80331", home_city="München", region="Bayern",
                          home_street="Marienplatz 9")


def src(n: int, section: str) -> Source:
    return Source(number=n, title="Frist und Form des Widerspruchs (SGG)",
                  url="https://www.gesetze-im-internet.de/sgg/__84.html", excerpt="",
                  score=.8, as_of="2026-10-30", collection="legal_knowledge", section=section)


def calculated_deadline() -> DeadlineResult:
    return DeadlineResult(status="calculated", deadline=date(2026, 11, 16),
                          rule="§ 84 Abs. 1 SGG", steps=[], reason=None)


def test_draft_contains_reasons_sources_and_marker(profile_p003):
    d = render_objection_draft(profile_p003, {"notice_date": "2026-10-12",
                                              "issuer": "Fiktive Kasse"},
                               ["Der Rollator ist ärztlich verordnet."],
                               [src(1, section="§ 84 SGG")], calculated_deadline())
    body = d.body_markdown
    assert "Widerspruch gegen Ihren Bescheid vom 12.10.2026" in body
    assert "1. Der Rollator ist ärztlich verordnet." in body and "§ 84 SGG" in body
    assert "FIKTIVER ENTWURF" in body
    assert "Jonas Testmann" in body and "Marienplatz 9" in body and "J555000111" in body
    assert "Fiktive Kasse" in body and "hiermit lege ich Widerspruch" in body
    assert "16.11.2026" in body and d.reasons == ["Der Rollator ist ärztlich verordnet."]


def test_draft_without_deadline_has_no_date_note(profile_p003):
    d = render_objection_draft(profile_p003, {"notice_date": None, "issuer": None}, ["Grund"],
                               [], DeadlineResult(status="not_determinable", deadline=None,
                                                  rule=None, steps=[],
                                                  reason="legal_remedy_unclear"))
    assert "Bescheid vom" in d.body_markdown and "Frist" not in d.body_markdown
