from langchain_core.messages import SystemMessage
from langgraph.runtime import Runtime
from pydantic import BaseModel, Field

from agent_graphs.prompts import ROUTE_PROMPT
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from domain import Intent
from model_gateway.policy import role_for

HISTORY_WINDOW = 6


class RouteDecision(BaseModel):
    intent: Intent
    confidence: float = Field(ge=0, le=1)


def intent_event_type(intent: Intent) -> str:
    name = "unclear" if intent == Intent.UNCLEAR else intent.value
    return f"intent.{name}.detected"


async def route_intent(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    history = state.get("messages", [])[-HISTORY_WINDOW:]
    decision = await turn.deps.gateway.structured(
        role_for(None, "route"), RouteDecision, [SystemMessage(ROUTE_PROMPT), *history],
        purpose="route", usage=turn.usage)
    await turn.emit(intent_event_type(decision.intent), {"confidence": decision.confidence},
                    actor_type="agent", data_classification="internal",
                    model_route=role_for(None, "route").value)
    return {"intent": decision.intent.value}
