"""Phase-1 acceptance (Spec 9): care, notice and benefit questions in three sessions."""

import asyncio
from pathlib import Path

import pytest

from event_contracts import Topic
from tests.end_to_end.conftest import answer_until_done, chat, confirm, first_notice, new_session
from tests.support.kafka import read_events

pytestmark = pytest.mark.e2e

ROOT = Path(__file__).resolve().parents[2]


def _has_complete_turn(events, conversation_id: str) -> bool:
    mine = [e for e in events if e.conversation_id == conversation_id]
    by_id = {e.event_id: e for e in mine}
    for end in (e for e in mine if e.event_type == "assistant.response.sent"):
        cur = end
        while cur is not None:
            if cur.event_type == "customer.message.received":
                return True
            cur = by_id.get(cur.causation_id)
    return False


def test_phase1_acceptance(api, settings):
    # benefits
    b = new_session(api, "P001")
    rb = chat(api, b, "Welche Leistungen hatte ich letztes Jahr?")
    assert any(t.tool_name == "get_benefit_history" and t.facts["table"]
               for t in rb.tool_results)
    assert rb.steps and rb.usage and rb.usage.total_tokens > 0

    # notice: data review → explanation with sources and deadline
    n = new_session(api, "P003")
    doc = first_notice(api, n)
    rn = chat(api, n, "Bitte erkläre mir meinen Bescheid.", document_id=doc)
    assert rn.pending_confirmation and rn.pending_confirmation.kind == "data_review"
    rn = confirm(api, n, rn.pending_confirmation.confirmation_id, "approve")
    assert rn.sources and "### Frist" in rn.answer and rn.rag_trace
    assert any(t.tool_name == "calculate_deadline" for t in rn.tool_results)
    assert rn.steps and rn.usage

    # care: clarification → sourced answer with rule-based next steps
    c = new_session(api, "P005")
    rc = chat(api, c, "Meine Mutter kommt allein nicht mehr zurecht. Was kann ich tun?")
    rc = answer_until_done(api, c, rc, replies={
        "care_role": "Ich frage für meine Mutter.",
        "support_need": "Sie braucht Hilfe beim Waschen und Anziehen.",
        "has_care_level": "Sie hat noch keinen Pflegegrad.",
        "living_situation": "Sie lebt allein zu Hause."})
    assert rc.sources and any(t.tool_name == "derive_next_steps" for t in rc.tool_results)
    assert rc.steps and rc.usage and rc.rag_trace and rc.rag_trace.variants

    # Kafka shows each conversation's event chain
    def done(evs):
        return all(_has_complete_turn(evs, s["conversation_id"]) for s in (b, n, c))

    events = asyncio.run(read_events(settings, [t.value for t in Topic], 20, done))
    assert done(events)

    # README carries the RAGAs results
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "| Collection | Variant | n | Faithfulness |" in readme
