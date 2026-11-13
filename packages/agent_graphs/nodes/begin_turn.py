from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime

from agent_graphs.runtime import TurnContext
from agent_graphs.state import PER_TURN_RESET, MainState


def last_user_text(state: MainState) -> str:
    for msg in reversed(state.get("messages", [])):
        if isinstance(msg, HumanMessage):
            return str(msg.content)
    return ""


async def begin_turn(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    text = last_user_text(state)
    # Never publish the message text; Postgres keeps it (ChatService).
    await turn.emit("customer.message.received", {"chars": len(text)},
                    actor_type="customer", data_classification="personal")
    return {**PER_TURN_RESET, "correlation_id": turn.events.correlation_id}
