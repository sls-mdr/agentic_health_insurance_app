"""Minimal scripted chat model for the lite graph tests (no main-repo imports)."""

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import PrivateAttr


class FakeChat(BaseChatModel):
    """Returns scripted AIMessages in order; records calls and bound tool names."""

    outputs: list[AIMessage]
    _calls: list[list[BaseMessage]] = PrivateAttr(default_factory=list)
    _bound: list[list[str]] = PrivateAttr(default_factory=list)
    _choices: list[Any] = PrivateAttr(default_factory=list)
    _cursor: int = PrivateAttr(default=0)

    def __init__(self, outputs: Sequence[AIMessage], **kw: Any) -> None:
        super().__init__(outputs=list(outputs), **kw)

    @property
    def _llm_type(self) -> str:
        return "fake-lite"

    @property
    def calls(self) -> list[list[BaseMessage]]:
        return self._calls

    @property
    def bound_tool_names(self) -> list[list[str]]:
        """Tool names of every bind_tools call, in order."""
        return self._bound

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kw: Any,
    ) -> ChatResult:
        self._calls.append(list(messages))
        if self._cursor >= len(self.outputs):
            raise AssertionError(f"FakeChat exhausted after {self._cursor} outputs")
        out = self.outputs[self._cursor]
        self._cursor += 1
        return ChatResult(generations=[ChatGeneration(message=out)])

    async def _agenerate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kw: Any,
    ) -> ChatResult:
        return self._generate(messages, stop, **kw)

    @property
    def tool_choices(self) -> list[Any]:
        """tool_choice of every bind_tools call (None when not given)."""
        return self._choices

    def bind_tools(self, tools: Any, **kw: Any) -> "FakeChat":
        self._choices.append(kw.get("tool_choice"))
        self._bound.append([getattr(t, "name", None) or t["function"]["name"] for t in tools])
        return self


def call(name: str, args: dict | None = None, id: str | None = None) -> AIMessage:
    """AIMessage with one tool call."""
    return AIMessage(
        "",
        tool_calls=[
            {"name": name, "args": args or {}, "id": id or f"call-{name}", "type": "tool_call"}
        ],
    )
