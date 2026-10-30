from typing import Literal, TypeVar

from langchain_core.messages import AIMessage, BaseMessage
from pydantic import BaseModel

from model_gateway.registry import ChatFactory, ModelRegistry
from model_gateway.roles import ModelRole
from model_gateway.usage import UsageRecord, usage_from_message

T = TypeVar("T", bound=BaseModel)

GatewayErrorCode = Literal["timeout", "budget_exhausted", "rate_limited", "unavailable",
                           "invalid_output"]


class GatewayError(Exception):
    def __init__(self, code: GatewayErrorCode, message: str = "") -> None:
        super().__init__(message or code)
        self.code = code


class ModelGateway:
    """The only path to a model. Every call appends one UsageRecord to `usage`."""

    def __init__(self, registry: ModelRegistry, factory: ChatFactory) -> None:
        self._registry = registry
        self._factory = factory

    def _chat(self, role: ModelRole):
        spec = self._registry.spec(role)
        return spec, self._factory(spec)

    async def complete(self, role: ModelRole, messages: list[BaseMessage], *, purpose: str,
                       usage: list[UsageRecord]) -> AIMessage:
        spec, chat = self._chat(role)
        msg = await chat.ainvoke(messages)
        usage.append(usage_from_message(msg, role=role, model=spec.model_name, purpose=purpose))
        return msg

    async def with_tools(self, role: ModelRole, messages: list[BaseMessage], tools: list[dict],
                         *, purpose: str, usage: list[UsageRecord]) -> AIMessage:
        spec, chat = self._chat(role)
        msg = await chat.bind_tools(tools).ainvoke(messages)
        usage.append(usage_from_message(msg, role=role, model=spec.model_name, purpose=purpose))
        return msg

    async def structured(self, role: ModelRole, schema: type[T], messages: list[BaseMessage],
                         *, purpose: str, usage: list[UsageRecord]) -> T:
        spec, chat = self._chat(role)
        method = "json_schema" if spec.strict_schema else "function_calling"
        runnable = chat.with_structured_output(schema, method=method, include_raw=True)
        out = await runnable.ainvoke(messages)
        raw = out.get("raw")
        if isinstance(raw, AIMessage):
            usage.append(usage_from_message(raw, role=role, model=spec.model_name,
                                            purpose=purpose))
        parsed = out.get("parsed")
        if out.get("parsing_error") is not None or not isinstance(parsed, schema):
            raise GatewayError("invalid_output", f"structured output for {purpose} invalid")
        return parsed
