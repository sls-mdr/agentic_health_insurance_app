import pytest

from event_contracts import (
    EVENT_TOPICS,
    EventContext,
    EventEnvelope,
    EventPublishError,
    InMemoryEventPublisher,
    Topic,
    emit,
    topic_for,
)

pytestmark = pytest.mark.unit


def test_new_event_chains_causation():
    ctx = EventContext(correlation_id="c1", conversation_id="conv", insured_person_id="P001")
    e1 = ctx.new_event(
        "customer.message.received", {}, actor_type="customer", data_classification="personal"
    )
    e2 = ctx.new_event(
        "intent.benefit_history.detected", {}, actor_type="agent", data_classification="internal"
    )
    assert e1.causation_id is None and e2.causation_id == e1.event_id
    assert e1.correlation_id == e2.correlation_id == "c1"
    assert ctx.last_event_id == e2.event_id


def test_topic_mapping():
    assert topic_for("tool.execution.completed") == Topic.TOOL_EXECUTIONS
    assert topic_for("callback.requested") == Topic.DOMAIN_EVENTS
    assert topic_for("input.validation.failed") == Topic.SECURITY_EVENTS
    with pytest.raises(KeyError):
        topic_for("made.up")


def test_catalog_complete():
    assert len(EVENT_TOPICS) == 5 + 20 + 9 + 10 + 7
    assert {t.value for t in Topic} == {
        "customer-interactions", "agent-decisions", "tool-executions",
        "domain-events", "security-events", "dead-letter-events",
    }


def test_envelope_json_roundtrip():
    ctx = EventContext(correlation_id="c", conversation_id="v", insured_person_id=None)
    e = ctx.new_event(
        "assistant.response.sent", {"chars": 10}, actor_type="agent",
        data_classification="internal",
    )
    assert EventEnvelope.model_validate_json(e.model_dump_json()) == e and e.event_version == 1
    assert e.occurred_at.tzinfo is not None


async def test_emit_optional_swallows_publish_error():
    pub = InMemoryEventPublisher()
    pub.fail = True
    ctx = EventContext(correlation_id="c", conversation_id="v", insured_person_id="P001")
    await emit(
        ctx, pub, "assistant.response.sent", {}, actor_type="agent",
        data_classification="internal",
    )
    with pytest.raises(EventPublishError):
        await emit(
            ctx, pub, "callback.requested", {}, actor_type="tool",
            data_classification="personal", required=True,
        )
