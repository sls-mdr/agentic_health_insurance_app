import asyncio
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Literal, TypeVar

import openai
from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel

from model_gateway.registry import ChatFactory, ModelRegistry
from model_gateway.roles import ModelRole
from model_gateway.usage import UsageRecord, usage_from_message

T = TypeVar("T", bound=BaseModel)

GatewayErrorCode = Literal["timeout", "budget_exhausted", "rate_limited", "unavailable",
                           "invalid_output"]
UsageHook = Callable[[UsageRecord], Awaitable[None]]


class GatewayError(Exception):
    def __init__(self, code: GatewayErrorCode, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


def map_provider_error(exc: Exception) -> GatewayError:
    """Translate provider/transport errors into one GatewayError code."""
    if isinstance(exc, GatewayError):
        return exc
    if isinstance(exc, (openai.APITimeoutError, asyncio.TimeoutError)):
        return GatewayError("timeout", type(exc).__name__)
    if isinstance(exc, openai.APIStatusError):
        if exc.status_code == 402:
            return GatewayError("budget_exhausted", "HTTP 402")
        if exc.status_code == 429:
            return GatewayError("rate_limited", "HTTP 429")
        return GatewayError("unavailable", f"HTTP {exc.status_code}")
    return GatewayError("unavailable", type(exc).__name__)


_PROVIDER_ERRORS = (openai.APIError, asyncio.TimeoutError, GatewayError)


class ModelGateway:
    """The only path to a model. Every call appends one UsageRecord to `usage`."""

    def __init__(self, registry: ModelRegistry, factory: ChatFactory,
                 on_usage: UsageHook | None = None, capture: deque | None = None) -> None:
        self.registry = registry
        self._factory = factory
        self._on_usage = on_usage
        # test-only (Settings.capture_cloud_prompts, local profile): texts sent to cloud roles
        self.capture = capture

    def with_usage_hook(self, on_usage: UsageHook) -> "ModelGateway":
        """A per-turn view of this gateway that reports usage to `on_usage`."""
        return ModelGateway(self.registry, self._factory, on_usage, self.capture)

    def _capture(self, role: ModelRole, purpose: str, messages: list[BaseMessage]) -> None:
        if self.capture is not None and role != ModelRole.PRIVATE_DATA:
            self.capture.append({"role": role.value, "purpose": purpose,
                                 "text": "\n".join(str(m.content) for m in messages)})

    async def _record(self, usage: list[UsageRecord], msg: AIMessage, role: ModelRole,
                      model: str, purpose: str) -> None:
        record = usage_from_message(msg, role=role, model=model, purpose=purpose)
        usage.append(record)
        if self._on_usage is not None:
            await self._on_usage(record)

    async def _invoke(self, runnable, messages):
        try:
            return await runnable.ainvoke(messages)
        except _PROVIDER_ERRORS as exc:
            raise map_provider_error(exc) from exc

    async def complete(self, role: ModelRole, messages: list[BaseMessage], *, purpose: str,
                       usage: list[UsageRecord]) -> AIMessage:
        spec = self.registry.spec(role)
        self._capture(role, purpose, messages)
        msg = await self._invoke(self._factory(spec), messages)
        await self._record(usage, msg, role, spec.model_name, purpose)
        return msg

    async def with_tools(self, role: ModelRole, messages: list[BaseMessage], tools: list[dict],
                         *, purpose: str, usage: list[UsageRecord]) -> AIMessage:
        spec = self.registry.spec(role)
        self._capture(role, purpose, messages)
        msg = await self._invoke(self._factory(spec).bind_tools(tools), messages)
        await self._record(usage, msg, role, spec.model_name, purpose)
        return msg

    async def structured(self, role: ModelRole, schema: type[T], messages: list[BaseMessage],
                         *, purpose: str, usage: list[UsageRecord]) -> T:
        spec = self.registry.spec(role)
        self._capture(role, purpose, messages)
        method = "json_schema" if spec.strict_schema else "function_calling"
        runnable = self._factory(spec).with_structured_output(schema, method=method,
                                                              include_raw=True)
        out = await self._invoke(runnable, messages)
        raw = out.get("raw")
        if isinstance(raw, AIMessage):
            await self._record(usage, raw, role, spec.model_name, purpose)
        parsed = out.get("parsed")
        if out.get("parsing_error") is not None or not isinstance(parsed, schema):
            raise GatewayError("invalid_output", f"structured output for {purpose} invalid")
        return parsed
