import pytest

from data_access.service_repository import inbox_kind
from event_contracts import EventContext

pytestmark = pytest.mark.unit


def ev(event_type: str, payload: dict):
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id="P005")
    return ctx.new_event(event_type, payload, actor_type="tool", data_classification="internal")


def test_callback_maps_to_callback_with_ref():
    assert inbox_kind(ev("callback.requested", {"callback_id": "CB-1"})) == ("callback", "CB-1")


def test_security_events_map_to_security():
    for t in ("security.crisis.detected", "security.injection.detected",
              "security.foreign_profile.denied"):
        assert inbox_kind(ev(t, {"source": "rule"})) == ("security", None)


def test_only_saved_objection_drafts_map():
    assert inbox_kind(ev("document.saved", {"document_id": "D1", "kind": "objection_draft"})) \
        == ("objection", "D1")
    assert inbox_kind(ev("document.saved", {"document_id": "D2", "kind": "other"})) is None
    assert inbox_kind(ev("objection.draft.created", {"reasons": 1})) is None
    assert inbox_kind(ev("assistant.response.sent", {})) is None


def test_master_data_change_maps_to_history_entry():
    event = ev("master_data.changed", {"change_id": "MD-1", "field": "address"})
    assert inbox_kind(event) == ("master_data", "MD-1")
    assert inbox_kind(ev("master_data.change.requested", {"field": "address"})) is None
