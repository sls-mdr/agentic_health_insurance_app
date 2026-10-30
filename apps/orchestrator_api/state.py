from collections.abc import Awaitable, Callable
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from orchestrator_api.service import ChatService


async def _always_ready() -> dict[str, bool]:
    return {"postgres": True, "chroma": True, "kafka": True}


@dataclass
class AppState:
    chat_service: ChatService
    readiness: Callable[[], Awaitable[dict[str, bool]]] = _always_ready
    stack: AsyncExitStack = field(default_factory=AsyncExitStack)
    cloud_prompts: Any = None  # deque, only with capture_cloud_prompts in the local profile

    async def close(self) -> None:
        await self.stack.aclose()

    @classmethod
    def from_graph_env(cls, env: Any, today: Callable[[], date] = date.today) -> "AppState":
        """Test wiring around tests.support.graph_env.GraphEnv."""
        state = cls(chat_service=ChatService(env.graph, env.deps, env.session_factory, today))
        state.stack.push_async_callback(env.close)
        return state
