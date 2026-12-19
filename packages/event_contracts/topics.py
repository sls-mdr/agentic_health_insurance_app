from enum import StrEnum


class Topic(StrEnum):
    CUSTOMER_INTERACTIONS = "customer-interactions"
    AGENT_DECISIONS = "agent-decisions"
    TOOL_EXECUTIONS = "tool-executions"
    DOMAIN_EVENTS = "domain-events"
    SECURITY_EVENTS = "security-events"
    DEAD_LETTER_EVENTS = "dead-letter-events"


def _map(topic: Topic, *types: str) -> dict[str, Topic]:
    return {t: topic for t in types}


EVENT_TOPICS: dict[str, Topic] = {
    **_map(
        Topic.CUSTOMER_INTERACTIONS,
        "customer.message.received", "assistant.response.sent",
        "action.confirmation.requested", "action.confirmation.granted",
        "action.confirmation.rejected",
    ),
    **_map(
        Topic.AGENT_DECISIONS,
        "intent.benefit_history.detected", "intent.notice_objection.detected",
        "intent.care_guidance.detected", "intent.master_data_change.detected",
        "intent.appointment.detected", "intent.later_phase.detected",
        "intent.unclear.detected", "model.usage.recorded",
        "model.private.response.created", "rag.query.rewritten",
        "rag.retrieval.completed", "rag.context.graded", "rag.answer.created",
        "care.role.clarified", "care.needs.collected", "care.knowledge.retrieved",
        "care.next_steps.created", "notice.analysis.requested",
        "notice.content.extracted", "deadline.calculated",
    ),
    **_map(
        Topic.TOOL_EXECUTIONS,
        "tool.execution.requested", "tool.execution.completed", "tool.execution.failed",
        "tool.execution.replayed", "master_data.current.loaded",
        "master_data.validation.completed", "profile.context.loaded",
        "appointment.search.requested", "appointment.search.completed",
    ),
    **_map(
        Topic.DOMAIN_EVENTS,
        "notice.data.confirmed", "objection.draft.created", "document.saved",
        "document.uploaded", "callback.requested",
        "master_data.change.requested", "master_data.changed",
        "appointment.booked", "appointment.cancelled", "profile.fact.saved",
    ),
    **_map(
        Topic.SECURITY_EVENTS,
        "input.validation.failed", "security.crisis.detected", "security.crisis.hint_shown",
        "security.injection.detected", "security.foreign_profile.denied",
        "security.tool.denied", "security.policy.violation",
    ),
}


def topic_for(event_type: str) -> Topic:
    """Return the topic of an event type; raises KeyError for unknown types."""
    return EVENT_TOPICS[event_type]
