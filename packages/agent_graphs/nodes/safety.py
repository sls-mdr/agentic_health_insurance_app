from langgraph.runtime import Runtime

from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState


async def safety(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    """M0: pass-through. Rules and classifier arrive in M1 Task 1.7."""
    return {}
