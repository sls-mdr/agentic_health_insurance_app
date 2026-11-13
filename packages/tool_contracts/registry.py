import asyncio
import time
from collections.abc import Iterable

import structlog
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import ValidationError

from event_contracts import emit
from tool_contracts.base import ToolCallContext, ToolError, ToolImpl, ToolResult, ToolSpec

logger = structlog.get_logger(__name__)


class ToolRegistry:
    """Validates arguments, enforces timeouts and audits every tool execution."""

    def __init__(self) -> None:
        self._tools: dict[str, tuple[ToolSpec, ToolImpl]] = {}

    def register(self, spec: ToolSpec, impl: ToolImpl) -> None:
        self._tools[spec.name] = (spec, impl)

    def spec(self, name: str) -> ToolSpec:
        return self._tools[name][0]

    def names(self) -> list[str]:
        return list(self._tools)

    def openai_tools(self, names: Iterable[str]) -> list[dict]:
        tools = []
        for name in names:
            spec = self.spec(name)
            schema = convert_to_openai_tool(spec.input_model)
            schema["function"]["name"] = spec.name
            schema["function"]["description"] = spec.purpose
            tools.append(schema)
        return tools

    async def execute(self, name: str, raw_args: dict, ctx: ToolCallContext) -> ToolResult:
        spec, impl = self._tools[name]
        common = {"actor_type": "tool", "data_classification": spec.data_classification,
                  "tool_name": name, "idempotency_key": ctx.idempotency_key}
        await emit(ctx.events, ctx.publisher, "tool.execution.requested",
                   {"argument_keys": sorted(raw_args)}, **common)
        started = time.monotonic()
        try:
            args = spec.input_model.model_validate(raw_args)
            async with asyncio.timeout(spec.timeout_s):
                output = await impl(args, ctx)
        except ValidationError as exc:
            return await self._fail(spec, ctx, "invalid_arguments", started, common,
                                    detail=[e["msg"] for e in exc.errors()])
        except TimeoutError:
            return await self._fail(spec, ctx, "timeout", started, common)
        except ToolError as exc:
            return await self._fail(spec, ctx, exc.code, started, common)
        facts = output.model_dump(mode="json")
        await emit(ctx.events, ctx.publisher, "tool.execution.completed",
                   {"duration_ms": _ms(started), "fact_keys": sorted(facts)},
                   status="success", **common)
        return ToolResult(tool_name=name, status="success", facts=facts,
                          display=spec.display)  # type: ignore[arg-type]

    async def _fail(self, spec: ToolSpec, ctx: ToolCallContext, code: str, started: float,
                    common: dict, detail: list[str] | None = None) -> ToolResult:
        logger.info("tool_failed", tool=spec.name, error_code=code)
        payload = {"duration_ms": _ms(started)}
        if detail:
            payload["validation_errors"] = detail
        await emit(ctx.events, ctx.publisher, "tool.execution.failed", payload,
                   status="error", error_code=code, **common)
        facts = {"validation_errors": detail} if detail else {}
        return ToolResult(tool_name=spec.name, status="error", error_code=code,
                          display=spec.display, facts=facts)  # type: ignore[arg-type]


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
