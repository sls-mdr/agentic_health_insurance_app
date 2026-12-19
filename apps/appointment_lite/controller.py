"""Glue between the Streamlit pages and the async runtime (testable without Streamlit).

Event loop: ``AsyncSqliteSaver`` holds one aiosqlite connection bound to the loop that
opened it. ``LiteEngine`` therefore owns a single long-lived event loop in a daemon
thread, opens ``lite_runtime`` once inside it and runs every coroutine there through
``asyncio.run_coroutine_threadsafe``. Streamlit's script threads only wait for results
(with a timeout); a closed engine raises instead of blocking. The app keeps one engine per
database file in ``st.cache_resource``.

``ChatSession`` holds what belongs to one browser session: the compiled graph for the
current developer settings, the cost tracker and the cost per answer.
"""

import asyncio
import threading
from collections.abc import Callable, Coroutine
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import uuid4

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.types import Command

from appointment_lite.bootstrap import LiteRuntime, lite_runtime
from appointment_lite.costs import CostTracker, TurnCost
from appointment_lite.graph import build_lite_graph, make_input_guard, thread_id
from appointment_lite.llm import MODELS, make_chat
from appointment_lite.settings import LiteSettings
from appointments.models import AppointmentError, Lang
from appointments.prompts import Tone
from appointments.slots import TZ
from appointments.texts import keys, tt
from appointments.tools import TOOL_DEFS, CancelAppointmentArgs, SaveProfileFactArgs

__all__ = [
    "MODELS",
    "AgentConfig",
    "ChatSession",
    "LiteEngine",
    "TurnResult",
    "close_all_engines",
]

TIMEOUT_S = 180  # one turn may call the model and the travel services several times
ALL_TOOLS = frozenset(d.name for d in TOOL_DEFS)


# --- model -------------------------------------------------------------------------------


@dataclass(frozen=True)
class AgentConfig:
    """Developer settings that define one agent (a change starts a new thread)."""

    model: str = MODELS[0]
    temperature: float = 0.2
    max_tokens: int = 1024
    tools: frozenset[str] = ALL_TOOLS


ChatFactory = Callable[[AgentConfig], BaseChatModel]


def model_available(settings: LiteSettings) -> bool:
    key = settings.openrouter_api_key
    return bool(key and key.get_secret_value().strip())


def default_chat_factory(settings: LiteSettings) -> ChatFactory:
    return lambda cfg: make_chat(cfg.model, cfg.temperature, cfg.max_tokens, settings)


# --- fact texts --------------------------------------------------------------------------


def fact_label(key: str, value: str | None, lang: Lang) -> str:
    """Fixed text of a fact (same lookup as the graph's confirmation text)."""
    norm = str(value).strip().lower() if value is not None else None
    for candidate in (f"fact.{key}.{norm}", f"fact.{key}"):
        if candidate in keys(lang):
            return tt(candidate, lang, value=value)
    return key if value is None else f"{key}: {value}"


# --- engine ------------------------------------------------------------------------------

_LIVE: set["LiteEngine"] = set()
_LIVE_LOCK = threading.Lock()


def close_all_engines() -> None:
    """Close every open engine (aiosqlite's worker threads would keep the process alive)."""
    with _LIVE_LOCK:
        engines = list(_LIVE)
    for engine in engines:
        engine.close()


# Runs before the interpreter joins non-daemon threads (as concurrent.futures does), so an
# open checkpointer connection cannot block shutdown. Private API: best effort.
try:
    threading._register_atexit(close_all_engines)  # type: ignore[attr-defined]
except (AttributeError, RuntimeError):  # pragma: no cover
    pass


class LiteEngine:
    """One background event loop with the runtime (database, seed, checkpointer) in it."""

    def __init__(self, settings: LiteSettings, travel: Any = None):
        self.settings = settings
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(
            target=self._loop.run_forever, name="appointment-lite-loop", daemon=True
        )
        self._thread.start()
        self._stack = AsyncExitStack()
        self._closed = False
        try:
            self.runtime: LiteRuntime = self.run(self._open(travel))
        except BaseException:
            self._stop()
            raise
        with _LIVE_LOCK:
            _LIVE.add(self)

    async def _open(self, travel: Any) -> LiteRuntime:
        return await self._stack.enter_async_context(lite_runtime(self.settings, travel))

    @property
    def alive(self) -> bool:
        return not self._closed and self._loop.is_running()

    def run[T](self, coro: Coroutine[Any, Any, T]) -> T:
        """Run a coroutine on the engine's loop and wait for its result."""
        if not self.alive:
            coro.close()
            raise RuntimeError("engine is closed")
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(TIMEOUT_S)

    def close(self) -> None:
        if self._closed:
            return
        try:
            if self._loop.is_running():
                asyncio.run_coroutine_threadsafe(self._stack.aclose(), self._loop).result(30)
        finally:
            self._stop()

    def _stop(self) -> None:
        self._closed = True
        with _LIVE_LOCK:
            _LIVE.discard(self)
        if self._loop.is_running():
            self._loop.call_soon_threadsafe(self._loop.stop)
        self._thread.join(timeout=5)
        if not self._loop.is_running():
            self._loop.close()

    # --- data for the pages ------------------------------------------------------------

    def persons(self) -> list:
        return self.run(self.runtime.persons.list_demo())

    def facts(self, person_id: str) -> list[dict]:
        async def load() -> list[dict]:
            current = await self.runtime.memory.current(person_id)
            return [f.model_dump() for _, f in sorted(current.items())]

        return self.run(load())

    def fact_history(self, person_id: str, key: str) -> list[dict]:
        async def load() -> list[dict]:
            return [f.model_dump() for f in await self.runtime.memory.history(person_id, key)]

        return self.run(load())

    def bookings(self, person_id: str) -> list[dict]:
        """All bookings of the person (newest first) with practice name and local time."""

        async def load() -> list[dict]:
            store = self.runtime.store
            rows = []
            for b in await store.bookings(person_id, include_cancelled=True):
                practice = await store.practice(b.practice_id)
                rows.append(
                    {
                        **b.model_dump(),
                        "start": b.start.astimezone(TZ),
                        "practice": practice.name if practice else b.practice_id,
                    }
                )
            return sorted(rows, key=lambda r: r["start"], reverse=True)

        return self.run(load())

    def cancellation_summary(self, person_id: str, booking_id: str, lang: Lang) -> str:
        """Fixed confirmation text. Raises AppointmentError with the real code (e.g.
        not_owner for someone else's or an unknown booking)."""
        return self.run(
            self.runtime.service_factory().cancellation_summary(
                person_id, CancelAppointmentArgs(booking_id=booking_id), lang
            )
        )

    def cancel(self, person_id: str, booking_id: str) -> dict:
        async def cancel() -> dict:
            try:
                return await self.runtime.service_factory().cancel(
                    person_id, CancelAppointmentArgs(booking_id=booking_id)
                )
            except AppointmentError as exc:
                return {"error": exc.code}

        return self.run(cancel())

    @staticmethod
    def revoke_summary(person_id: str, key: str, value: str, lang: Lang) -> str:
        return tt("confirm.fact_revoke", lang, fact=fact_label(key, value, lang))

    def revoke_fact(self, person_id: str, key: str, expected: str) -> dict:
        """Forget a fact (MemoryStore.save with value=None) after the page's confirmation.

        ``expected`` is the value the person saw: a changed fact answers stale_value.
        """
        reference = f"ui-revoke:{uuid4()}"

        async def revoke() -> dict:
            try:
                return await self.runtime.service_factory().save_fact(
                    person_id,
                    SaveProfileFactArgs(key=key, value=None, expected=expected),
                    conversation_id="ui:memory",
                    confirmation_reference=reference,
                    idempotency_key=reference,
                )
            except AppointmentError as exc:
                return {"error": exc.code}

        return self.run(revoke())


# --- chat --------------------------------------------------------------------------------


@dataclass
class TurnResult:
    """ok: answered; pending: a confirmation is open (interrupt holds it);
    refused: the input guard stopped it (code); no_model: no API key;
    stale: the answered confirmation is no longer the open one, nothing was done.
    A new message refused because a confirmation is open: pending with code "blocked"."""

    status: Literal["ok", "pending", "refused", "no_model", "stale"]
    code: str | None = None
    interrupt: dict | None = None


@dataclass
class ChatSession:
    engine: LiteEngine
    chat_factory: ChatFactory
    costs: CostTracker = field(default_factory=CostTracker)
    answer_costs: dict[str, TurnCost] = field(default_factory=dict)
    _open_cost: dict[str, TurnCost] = field(default_factory=dict)  # thread -> cost so far
    _graphs: dict[AgentConfig, Any] = field(default_factory=dict)
    _guard: Callable[[str], str | None] = field(default_factory=make_input_guard)
    _locks: dict[str, asyncio.Lock] = field(default_factory=dict)  # used on the engine loop

    def graph(self, cfg: AgentConfig):
        if cfg not in self._graphs:
            self._graphs[cfg] = build_lite_graph(
                self.engine.runtime.service_factory,
                self.chat_factory(cfg),
                set(cfg.tools),
                self.engine.runtime.checkpointer,
            )
        return self._graphs[cfg]

    @staticmethod
    def config(person_id: str, session_id: str) -> dict:
        return {"configurable": {"thread_id": thread_id(person_id, session_id)}}

    def _state(self, person_id: str, session_id: str, cfg: AgentConfig):
        return self.engine.run(self.graph(cfg).aget_state(self.config(person_id, session_id)))

    def messages(self, *, person_id: str, session_id: str, cfg: AgentConfig) -> list[AnyMessage]:
        return list(self._state(person_id, session_id, cfg).values.get("messages", []))

    def pending(self, *, person_id: str, session_id: str, cfg: AgentConfig) -> dict | None:
        """The open confirmation of the thread or None.

        The dict is the interrupt payload ({tool, args, kind, summary}) plus
        ``interrupt_id``: the answer must name it (see ``resume``).
        """
        return _first_interrupt(self._state(person_id, session_id, cfg))

    def send(
        self,
        text: str,
        *,
        person_id: str,
        session_id: str,
        tone: Tone,
        cfg: AgentConfig,
        model_ready: bool = True,
    ) -> TurnResult:
        code = self._guard(text)
        if code is not None:
            return TurnResult("refused", code=code)
        if not model_ready:
            return TurnResult("no_model")
        payload = {"messages": [HumanMessage(text)], "person_id": person_id, "tone": tone}
        return self.engine.run(self._ainvoke(payload, person_id, session_id, cfg, expect=None))

    def resume(
        self,
        approve: bool,
        interrupt_id: str,
        *,
        person_id: str,
        session_id: str,
        cfg: AgentConfig,
    ) -> TurnResult:
        """Answer exactly the confirmation ``interrupt_id``. If another one (or none) is
        open now, nothing happens and the result is ``stale``: a second click on a
        dialog never approves the next confirmation the person has not seen yet."""
        resume = Command(resume={"approve": approve})
        return self.engine.run(
            self._ainvoke(resume, person_id, session_id, cfg, expect=interrupt_id)
        )

    async def _ainvoke(
        self, payload: Any, person_id: str, session_id: str, cfg: AgentConfig, expect: str | None
    ) -> TurnResult:
        """Check and invoke in one step on the engine loop, one turn per thread at a time.

        ``expect`` None: a new message, refused while a confirmation is open (a message now
        would leave tool calls without an answer). Else: the id of the answered interrupt.
        """
        tid = thread_id(person_id, session_id)
        graph = self.graph(cfg)
        config = self.config(person_id, session_id)
        async with self._locks.setdefault(tid, asyncio.Lock()):
            state = await graph.aget_state(config)
            open_ = _first_interrupt(state)
            if expect is None and open_ is not None:
                return TurnResult("pending", code="blocked", interrupt=open_)
            if expect is not None and (open_ is None or open_["interrupt_id"] != expect):
                return TurnResult("stale", interrupt=open_)
            before = {m.id for m in state.values.get("messages", [])}
            out = await graph.ainvoke(payload, config)
        for msg in out.get("messages", []):
            if isinstance(msg, AIMessage) and msg.id not in before:
                acc = self._open_cost.get(tid, TurnCost()) + self.costs.add(msg)
                if msg.tool_calls:
                    self._open_cost[tid] = acc
                else:  # the answer carries the cost of every model call of its turn
                    self.answer_costs[msg.id] = acc
                    self._open_cost.pop(tid, None)
        interrupts = out.get("__interrupt__") or ()
        if interrupts:
            return TurnResult("pending", interrupt=_payload(interrupts[0]))
        return TurnResult("ok")


def _payload(it: Any) -> dict:
    # Interrupt.id names the node run, which is the same for every sequential interrupt
    # of one tool round; the tool call id tells those confirmations apart
    return {**it.value, "interrupt_id": f"{it.id}:{it.value.get('call_id', '')}"}


def _first_interrupt(state: Any) -> dict | None:
    for it in getattr(state, "interrupts", ()) or ():
        return _payload(it)
    for task in getattr(state, "tasks", ()) or ():
        for it in task.interrupts:
            return _payload(it)
    return None
