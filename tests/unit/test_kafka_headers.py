import pytest

from event_contracts import EventContext
from event_contracts.publishers import kafka_headers

pytestmark = pytest.mark.unit


def test_headers_carry_type_use_case_actor_classification():
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id="P1",
                       use_case="care_guidance")
    e = ctx.new_event("callback.requested", {}, actor_type="tool",
                      data_classification="personal")
    assert dict(kafka_headers(e)) == {
        "event_type": b"callback.requested", "use_case": b"care_guidance",
        "actor_type": b"tool", "data_classification": b"personal"}


def test_empty_use_case_header_is_left_out():
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id=None)
    e = ctx.new_event("customer.message.received", {}, actor_type="customer",
                      data_classification="personal")
    assert "use_case" not in dict(kafka_headers(e))
