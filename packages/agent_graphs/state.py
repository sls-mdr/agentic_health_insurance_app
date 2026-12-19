from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class MainState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    insured_person_id: str
    conversation_id: str
    correlation_id: str
    active_use_case: str | None
    awaiting_input: bool
    intent: str | None
    answer: str | None
    sources: list[dict]
    tool_results: list[dict]
    rag_trace: dict | None
    pending: dict | None
    decision: dict | None
    blocked: bool
    crisis_hint: bool  # a crisis term occurred, the classifier did not block: add help text
    care: dict
    notice: dict
    master_data: dict  # open draft: {"field", "proposed"} or empty
    care_message_ids: list[str]  # the only messages that may reach a cloud model
    document_id: str | None
    language: str  # answer language of the last appointment turn ("de" | "en")
    last_clear_language: str | None  # language of the last unambiguous input
    appointment: dict  # {"travel_consent": {"home": bool, "work": bool}}, per conversation


PER_TURN_RESET: dict = {
    "answer": None, "sources": [], "tool_results": [], "rag_trace": None,
    "blocked": False, "crisis_hint": False, "intent": None,
    # a new message abandons any open confirmation (a later confirm gets 409)
    "pending": None, "decision": None,
}
