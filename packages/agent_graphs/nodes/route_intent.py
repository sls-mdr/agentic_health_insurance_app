from langchain_core.messages import SystemMessage
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field

from agent_graphs.prompts import ROUTE_PROMPT, delimit_user_messages
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from domain import Intent
from model_gateway.policy import role_for

HISTORY_WINDOW = 6
SWITCH_CONFIDENCE = 0.6
USE_CASE_INTENTS = {Intent.BENEFIT_HISTORY, Intent.NOTICE_OBJECTION, Intent.CARE_GUIDANCE,
                    Intent.MASTER_DATA_CHANGE, Intent.APPOINTMENT_BOOKING}
# event names that differ from the intent value (Story 3: intent.appointment.detected)
_EVENT_NAMES = {Intent.UNCLEAR: "unclear", Intent.APPOINTMENT_BOOKING: "appointment"}


class RouteDecision(BaseModel):
    intent: Intent
    confidence: float = Field(ge=0, le=1)


def intent_event_type(intent: Intent) -> str:
    name = _EVENT_NAMES.get(intent, intent.value)
    return f"intent.{name}.detected"


def apply_sticky_rule(decision: RouteDecision, active: str | None,
                      awaiting: bool) -> tuple[Intent, bool]:
    """Returns (intent, switched). While a flow waits for an answer, stay in it unless the
    model sees a different use case with enough confidence."""
    if not (awaiting and active):
        return decision.intent, False
    if decision.intent in (Intent.UNCLEAR, Intent(active)):
        return Intent(active), False
    if decision.intent in USE_CASE_INTENTS and decision.confidence >= SWITCH_CONFIDENCE:
        return decision.intent, True
    return Intent(active), False


async def route_intent(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    active, awaiting = state.get("active_use_case"), bool(state.get("awaiting_input"))
    history = delimit_user_messages(state.get("messages", [])[-HISTORY_WINDOW:])
    flow = SystemMessage(f"active_use_case: {active or 'none'}; awaiting_input: {awaiting}")
    decision = await turn.gateway.structured(
        role_for(None, "route"), RouteDecision, [SystemMessage(ROUTE_PROMPT), flow, *history],
        purpose="route", usage=turn.usage)
    intent, switched = apply_sticky_rule(decision, active, awaiting)
    await turn.emit(intent_event_type(intent),
                    {"confidence": decision.confidence, "model_intent": decision.intent.value,
                     "sticky": intent != decision.intent, "switched": switched},
                    actor_type="agent", data_classification="internal",
                    model_route=role_for(None, "route").value)
    update: dict = {"intent": intent.value}
    if switched:
        # abandon the old flow's state
        update.update({"care": {}, "notice": {}, "master_data": {}, "awaiting_input": False})
    if intent != Intent.APPOINTMENT_BOOKING and state.get("appointment"):
        # leaving the appointment flow drops its consents (asked again when coming back)
        update["appointment"] = {}
    return update
