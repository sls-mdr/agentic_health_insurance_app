"""Scripted test doubles for models (and later the knowledge store)."""

from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun, CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, PrivateAttr

from model_gateway import ChatFactory, ModelRole, ModelSpec

DEFAULT_USAGE = {"input_tokens": 5, "output_tokens": 3, "total_tokens": 8}


class FakeChatModel(BaseChatModel):
    """Returns scripted outputs in order and records every received message list."""

    outputs: list[Any]
    # schema -> instance returned when a structured call's next scripted output is not of
    # that schema (e.g. a safe SafetyVerdict, so graph tests need not script every turn)
    default_structured: dict[Any, Any] = {}
    _calls: list[list[BaseMessage]] = PrivateAttr(default_factory=list)
    _cursor: int = PrivateAttr(default=0)

    def __init__(self, outputs: Sequence[Any], **kw: Any) -> None:
        super().__init__(outputs=list(outputs), **kw)

    def _peek(self) -> Any:
        return self.outputs[self._cursor] if self._cursor < len(self.outputs) else None

    @property
    def calls(self) -> list[list[BaseMessage]]:
        return self._calls

    @property
    def _llm_type(self) -> str:
        return "fake-scripted"

    def _next(self, messages: list[BaseMessage]) -> Any:
        self._calls.append(list(messages))
        if self._cursor >= len(self.outputs):
            raise AssertionError(f"FakeChatModel exhausted after {self._cursor} outputs")
        out = self.outputs[self._cursor]
        self._cursor += 1
        return out

    def _generate(self, messages: list[BaseMessage], stop: list[str] | None = None,
                  run_manager: CallbackManagerForLLMRun | None = None, **kw: Any) -> ChatResult:
        out = self._next(messages)
        if isinstance(out, Exception):
            raise out
        if not isinstance(out, AIMessage):
            raise AssertionError(f"expected AIMessage, got {type(out).__name__}")
        if out.usage_metadata is None:
            out = out.model_copy(update={"usage_metadata": DEFAULT_USAGE})
        return ChatResult(generations=[ChatGeneration(message=out)])

    async def _agenerate(self, messages: list[BaseMessage], stop: list[str] | None = None,
                         run_manager: AsyncCallbackManagerForLLMRun | None = None,
                         **kw: Any) -> ChatResult:
        return self._generate(messages, stop, **kw)

    def bind_tools(self, tools: Any, **kw: Any) -> "FakeChatModel":
        return self

    def with_structured_output(self, schema: Any, *, include_raw: bool = False, **kw: Any):
        def run(messages: Any) -> Any:
            msgs = messages if isinstance(messages, list) else [messages]
            default = self.default_structured.get(schema)
            if default is not None and not isinstance(self._peek(), schema):
                self._calls.append(list(msgs))
                out = default
            else:
                out = self._next(msgs)
            if isinstance(out, Exception):
                raise out
            raw = AIMessage("", usage_metadata=DEFAULT_USAGE)
            if include_raw:
                ok = isinstance(out, BaseModel)
                return {"raw": raw, "parsed": out if ok else None,
                        "parsing_error": None if ok else ValueError("unparseable")}
            return out

        return RunnableLambda(run)


def scripted_factory(by_role: dict[ModelRole, FakeChatModel]) -> ChatFactory:
    def factory(spec: ModelSpec) -> BaseChatModel:
        return by_role[spec.role]

    return factory


def make_hit(cid: str, score: float, *, collection: str = "legal_knowledge",
             section: str = "§ 84 Abs. 1 SGG", title: str = "§ 84 Frist und Form (SGG)",
             text: str = "Der Widerspruch ist binnen eines Monats einzureichen.",
             doc_type: str = "law"):
    from rag.models import ChunkMetadata, Hit

    return Hit(chunk_id=cid, text=text, score=score, metadata=ChunkMetadata(
        chunk_id=cid, collection=collection, source=cid.split(":")[1] if ":" in cid else cid,
        url=f"https://example.org/{cid}", title=title, section=section, as_of="2026-10-30",
        doc_type=doc_type, embedding_model="m", content_hash="h"))


class FakeKnowledgeStore:
    """Returns preset hits per (collection, query substring); default hits otherwise."""

    def __init__(self, presets: dict | None = None, default_score: float = 0.8) -> None:
        self.presets = presets or {}
        self.default_score = default_score
        self.queries: list[tuple[str, str]] = []

    @property
    def queries_count(self) -> int:
        return len(self.queries)

    async def query(self, name: str, text: str, k: int, where: dict | None = None):
        self.queries.append((name, text))
        for (collection, needle), hits in self.presets.items():
            if collection == name and needle.lower() in text.lower():
                return hits[:k]
        s = self.default_score
        return [make_hit(f"{name}:doc{i}:000", s - i * 0.05, collection=name,
                         section=f"Abschnitt {i}", title=f"Quelle {i}") for i in range(3)][:k]
