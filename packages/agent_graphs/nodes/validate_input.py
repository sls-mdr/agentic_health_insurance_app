from langgraph.runtime import Runtime

from agent_graphs.nodes.begin_turn import last_user_text
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from domain.texts import t

MAX_CHARS = 2000


async def validate_input(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    text = last_user_text(state).strip()
    code = "empty" if not text else "too_long" if len(text) > MAX_CHARS else None
    if code is None:
        return {}
    await runtime.context.emit("input.validation.failed", {"code": code},
                               actor_type="system", data_classification="internal",
                               error_code=code)
    return {"blocked": True, "answer": t(f"validation.{code}")}
