"""Checks at startup that the private route has a ZDR endpoint with tool calling."""

from typing import Literal

import openai
import structlog
from langchain_core.messages import HumanMessage

from model_gateway.registry import ChatFactory, ModelRegistry
from model_gateway.roles import ModelRole

logger = structlog.get_logger(__name__)

PING_TOOL = {"type": "function", "function": {
    "name": "ping", "description": "Health check.",
    "parameters": {"type": "object", "properties": {}}}}

ProbeResult = Literal["zdr", "no_training_only", "unavailable"]


async def _try(registry: ModelRegistry, factory: ChatFactory) -> bool:
    chat = factory(registry.spec(ModelRole.PRIVATE_DATA))
    try:
        await chat.bind_tools([PING_TOOL]).ainvoke([HumanMessage("ping")])
        return True
    except openai.NotFoundError:
        return False


async def probe_private_route(registry: ModelRegistry, factory: ChatFactory) -> ProbeResult:
    """Try ZDR first; fall back to data_collection=deny only (design 6.12)."""
    settings = registry.settings
    try:
        if settings.private_route_mode == "zdr" and await _try(registry, factory):
            return "zdr"
        settings.private_route_mode = "no_training_only"
        if await _try(registry, factory):
            logger.warning("private_route_degraded", mode="no_training_only")
            return "no_training_only"
    except Exception as exc:  # network, auth, budget: report, never crash startup
        logger.error("private_route_probe_failed", error=type(exc).__name__)
    return "unavailable"
