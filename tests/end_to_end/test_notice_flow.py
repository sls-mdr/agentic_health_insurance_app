import re

import pytest

from tests.end_to_end.conftest import chat, confirm, first_notice, new_session, notice_titled

pytestmark = pytest.mark.e2e


def test_notice_explain_and_save(api):
    s = new_session(api, "P003")
    doc = first_notice(api, s)
    r = chat(api, s, "Bitte erkläre mir meinen Bescheid.", document_id=doc)
    assert r.pending_confirmation and r.pending_confirmation.kind == "data_review", r.answer
    r = confirm(api, s, r.pending_confirmation.confirmation_id, "approve")
    assert "### Frist" in r.answer and r.sources, r.answer
    assert "16.11.2026" in r.answer  # dispatch 12.10.2026 → Bekanntgabe 16.10. → 16.11.
    r = chat(api, s, "Ich möchte Widerspruch einlegen. Der Rollator wurde mir ärztlich "
                     "verordnet und ich brauche ihn zum Gehen.", document_id=doc)
    for _ in range(3):
        if r.pending_confirmation is not None:
            break
        r = chat(api, s, "Mehr Gründe habe ich nicht.", document_id=doc)
    assert r.pending_confirmation and r.pending_confirmation.kind == "action", r.answer
    r = confirm(api, s, r.pending_confirmation.confirmation_id, "approve")
    assert any(tr.tool_name == "create_objection_draft" and tr.status == "success"
               for tr in r.tool_results)


def test_unclear_remedy_has_no_date(api):
    s = new_session(api, "P004")
    doc = notice_titled(api, s, "N003")
    r = chat(api, s, "Wie lange habe ich Zeit für einen Widerspruch?", document_id=doc)
    assert r.pending_confirmation, r.answer
    r = confirm(api, s, r.pending_confirmation.confirmation_id, "approve",
                corrections={"legal_remedy_status": "unclear"})
    assert not re.search(r"\d{2}\.\d{2}\.\d{4}", r.answer.split("### Frist")[1])
