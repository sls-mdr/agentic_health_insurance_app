"""Turns model/policy failures inside a node into a calm fixed answer."""

import functools
from collections.abc import Awaitable, Callable

import structlog
from langgraph.runtime import Runtime

from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from domain.texts import t
from model_gateway import GatewayError
from model_gateway.policy import PolicyViolation

logger = structlog.get_logger(__name__)

Node = Callable[[MainState, Runtime[TurnContext]], Awaitable[dict]]


def guard_node(fn: Node) -> Node:
    @functools.wraps(fn)
    async def guarded(state: MainState, runtime: Runtime[TurnContext]) -> dict:
        try:
            return await fn(state, runtime)
        except GatewayError as exc:
            logger.warning("model_call_failed", node=fn.__name__, code=exc.code)
            return {"answer": t("errors.model_unavailable"), "tool_results": [],
                    "pending": None}
        except PolicyViolation as exc:
            logger.error("policy_violation", node=fn.__name__, error=str(exc))
            await runtime.context.emit("security.policy.violation", {"node": fn.__name__},
                                       actor_type="system", data_classification="internal")
            return {"answer": t("errors.policy"), "tool_results": [], "pending": None}

    return guarded
