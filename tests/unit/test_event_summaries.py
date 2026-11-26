import pytest

from event_contracts import EVENT_TOPICS, EventContext
from event_contracts.summaries import SAFE_FIELDS, describe

pytestmark = pytest.mark.unit

UNSAFE = {"phone": "0151 999", "first_name": "Erika", "insurance_number": "M123456789",
          "topic": "Pflegeberatung für Mutter", "text": "Ich will nicht mehr",
          "message": "GEHEIM-TEXT-42", "summary": "Rückruf an Erika Muster"}


def test_every_event_type_has_own_text():
    texts = {t: describe(t, {}) for t in EVENT_TOPICS}
    assert all(texts.values())
    assert len(set(texts.values())) == len(texts)  # no shared fallback


def test_callback_text():
    s = describe("callback.requested", {"callback_id": "CB-1", "contact_point_id": "CP-03",
                                        "preferred_time": "nachmittags"})
    assert s.startswith("Rückruf angefragt") and "CP-03" in s and "nachmittags" in s


def test_no_personal_values_in_any_text():
    for t in EVENT_TOPICS:
        s = describe(t, dict(UNSAFE))
        assert not any(v in s for v in UNSAFE.values()), t
    assert not set(UNSAFE) & SAFE_FIELDS


def test_unknown_type_gets_default_text():
    assert describe("foo.bar.happened", {}) == "Ereignis: foo.bar.happened"


def test_new_event_sets_summary():
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id=None)
    e = ctx.new_event("security.crisis.detected", {"source": "rule"}, actor_type="system",
                      data_classification="internal")
    assert e.summary == describe("security.crisis.detected", {"source": "rule"})


def test_callback_time_is_german():
    s = describe("callback.requested", {"contact_point_id": "CP-1", "preferred_time": "afternoon"})
    assert "nachmittags" in s and "afternoon" not in s
    assert "egal" in describe("callback.requested", {"preferred_time": "any"})


def test_describe_never_raises_for_any_payload_values():
    odd = {f: v for f in SAFE_FIELDS for v in ([1, 2],)}
    for t in EVENT_TOPICS:
        for payload in (odd, {f: {"a": 1} for f in SAFE_FIELDS}, {f: None for f in SAFE_FIELDS}):
            assert isinstance(describe(t, payload), str)
    assert "2" in describe("rag.answer.created", {"cited": [1, 2]})
