from langchain_core.messages import HumanMessage
from langgraph.runtime import Runtime

from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from domain.texts import t
from security.input_validation import ValidationProblem, validate_chat_input


async def validate_input(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    last = next((m for m in reversed(state.get("messages", []))
                 if isinstance(m, HumanMessage)), None)
    raw = str(last.content) if last is not None else ""
    result = validate_chat_input(raw, state.get("insured_person_id", ""))
    if isinstance(result, ValidationProblem):
        await runtime.context.emit("input.validation.failed", {"code": result.code},
                                   actor_type="system", data_classification="internal",
                                   error_code=result.code)
        return {"blocked": True, "answer": t(f"validation.{result.code}")}
    if last is not None and result.message != raw:
        # same id → add_messages replaces the raw message with the cleaned one
        return {"messages": [HumanMessage(result.message, id=last.id)]}
    return {}
