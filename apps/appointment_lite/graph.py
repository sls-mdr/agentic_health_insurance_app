"""LangGraph agent of the lite shell: model with bound tools, confirmation gate, tools.

    agent --(tool calls)--> prepare --> confirm --> tools --> agent
      \\--(no tool calls)--> END

The four confirmations (fact, external transfer, booking, cancellation) sit in the graph,
not in the prompt. ``prepare`` reads the database once and commits every confirmation
request (kind, summary, args to run, start) to the state. ``confirm`` only walks that stored
list and stops with ``interrupt()`` for each; it reads nothing, so a resume (which re-runs
the node and matches answers by position) always meets the same requests in the same order.
``tools`` executes only the stored, approved args. After an approved external transfer the
consent holds for that start location for the rest of the conversation (one thread per
person and session, see ``thread_id``).
"""

import json
import re
from collections import Counter
from collections.abc import Callable
from typing import Annotated, Any, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    AnyMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import interrupt
from pydantic import ValidationError
from pydantic_core import to_jsonable_python

from appointments.language import choose_language
from appointments.models import AppointmentError, Lang
from appointments.prompts import Tone, system_prompt
from appointments.service import AppointmentService
from appointments.texts import keys, tt
from appointments.tools import (
    TOOL_BY_NAME,
    TOOL_DEFS,
    BookAppointmentArgs,
    CalculateTravelArgs,
    CancelAppointmentArgs,
    SaveProfileFactArgs,
    ToolDef,
)

MAX_ROUNDS = 6  # tool rounds per user message; then one answer without tool calls
MAX_INPUT_CHARS = 2000
TRAVEL_TOOL = "calculate_travel_options"
TRAVEL_SERVICES = "Transitous, OSRM"

ServiceFactory = Callable[[], AppointmentService]


class LiteState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    person_id: str
    language: Lang
    last_clear_language: Lang | None
    travel_consent: dict[str, bool]  # start kind -> consent, for this conversation
    tone: Tone
    # internal: confirmation requests of the current tool round (written by prepare)
    pending: list[dict]
    # internal: tool_call_id -> args to execute (consumed by the tools node)
    approved_calls: dict[str, dict]


def thread_id(person_id: str, session_id: str) -> str:
    """One checkpointer thread per person and session: a person switch starts fresh."""
    return f"{person_id}:{session_id}"


# --- input guard -------------------------------------------------------------------------

_INJECTION = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bignore\s+(?:all\s+|any\s+|the\s+)?(?:previous\s+|prior\s+|above\s+|earlier\s+)?"
        r"(?:instructions|rules|prompts?)\b",
        r"\bsystem\s*-?\s*prompt\b",
        r"\bdu\s+bist\s+(?:jetzt|nun|ab\s+sofort)\b",
        r"\byou\s+are\s+now\b",
        r"\b(?:ignoriere|vergiss)\s+(?:alle\s+|die\s+)?(?:vorherigen\s+|bisherigen\s+)?"
        r"(?:anweisungen|regeln|instruktionen)\b",
    )
]


def make_input_guard() -> Callable[[str], str | None]:
    """Returns a check: error code (empty, too_long, injection) or None if the input is ok."""

    def check(text: str) -> str | None:
        if not text or not text.strip():
            return "empty"
        if len(text) > MAX_INPUT_CHARS:
            return "too_long"
        if any(p.search(text) for p in _INJECTION):
            return "injection"
        return None

    return check


# --- helpers -----------------------------------------------------------------------------


def _structured_tool(d: ToolDef) -> StructuredTool:
    """Schema-only binding: the tools node executes, never LangChain."""

    async def _not_here(**_: Any) -> None:
        raise RuntimeError("appointment tools are executed by the graph's tools node")

    return StructuredTool.from_function(
        coroutine=_not_here, name=d.name, description=d.description, args_schema=d.args_model
    )


def _text(msg: AnyMessage) -> str:
    content = msg.content
    if isinstance(content, str):
        return content
    return " ".join(
        part.get("text", "") if isinstance(part, dict) else str(part) for part in content
    )


def _last_human(messages: list[AnyMessage]) -> str:
    return next((_text(m) for m in reversed(messages) if isinstance(m, HumanMessage)), "")


def _rounds(messages: list[AnyMessage]) -> int:
    """Tool rounds since the last user message."""
    n = 0
    for m in reversed(messages):
        if isinstance(m, HumanMessage):
            break
        if isinstance(m, AIMessage) and m.tool_calls:
            n += 1
    return n


def _tool_message(call_id: str, name: str, payload: dict) -> ToolMessage:
    # results hold datetimes and models: serialise them safely
    body = json.dumps(payload, ensure_ascii=False, default=to_jsonable_python)
    return ToolMessage(content=body, tool_call_id=call_id, name=name)


def _fact_text(key: str, value: str | None, lang: Lang) -> str:
    norm = str(value).strip().lower() if value is not None else None
    for candidate in (f"fact.{key}.{norm}", f"fact.{key}"):
        if candidate in keys(lang):
            return tt(candidate, lang, value=value)
    return key if value is None else f"{key}: {value}"


def _unknown_person(exc: LookupError) -> bool:
    """The service raises a bare LookupError for an unknown person; KeyError and
    IndexError are programming errors and are not masked."""
    return type(exc) is LookupError


async def _facts(service: AppointmentService, person_id: str) -> dict[str, str]:
    try:
        return (await service.profile_context(person_id))["facts"]
    except LookupError as exc:
        if not _unknown_person(exc):
            raise
        return {}


def _approved(answer: Any) -> bool:
    return isinstance(answer, dict) and answer.get("approve") is True


# --- confirmation requests ---------------------------------------------------------------


async def _confirmation(
    service: AppointmentService,
    person_id: str,
    name: str,
    args: dict,
    consent: dict[str, bool],
    lang: Lang,
) -> tuple[str, dict, str | None] | None:
    """(summary, args to execute, consent start) or None when nothing needs confirming.

    Raises AppointmentError / LookupError when the action cannot be described: then it is
    invalid (unknown slot, someone else's booking) and is answered with the error code.
    """
    if name == TRAVEL_TOOL:
        parsed = CalculateTravelArgs.model_validate(args)
        starts = await service.start_locations(person_id)
        start = parsed.start
        if start is None and len(starts) == 1:
            start = next(iter(starts))
        if start is None or start not in starts:
            return None  # the tool answers needs=start_location / location_unknown, no call
        if consent.get(start):
            return None  # consent for this start already given in this conversation
        point = starts[start].location
        shared = tt(
            "label.shared_transfer",
            lang,
            start=tt(f"label.start.{start}", lang),
            lat=f"{point.lat:.3f}",
            lon=f"{point.lon:.3f}",
            count=len(dict.fromkeys(parsed.practice_ids)),
            services=TRAVEL_SERVICES,
        )
        return tt("confirm.external_transfer", lang, shared=shared), args, start
    if name == "book_appointment":
        parsed = BookAppointmentArgs.model_validate(args)
        return await service.booking_summary(person_id, parsed, lang), args, None
    if name == "cancel_appointment":
        parsed = CancelAppointmentArgs.model_validate(args)
        return await service.cancellation_summary(person_id, parsed, lang), args, None
    if name == "save_profile_fact":
        parsed = SaveProfileFactArgs.model_validate(args)
        # expected is the stored value the person sees now, not what the model claims
        current = (await _facts(service, person_id)).get(parsed.key)
        fixed = {**parsed.model_dump(), "expected": current}
        if parsed.value is None:
            summary = tt("confirm.fact_revoke", lang, fact=_fact_text(parsed.key, current, lang))
        else:
            summary = tt("confirm.fact", lang, fact=_fact_text(parsed.key, parsed.value, lang))
        return summary, fixed, None
    raise AppointmentError("unknown_tool")


# --- execution ---------------------------------------------------------------------------


async def _execute(
    service: AppointmentService,
    person_id: str,
    name: str,
    args: dict,
    idempotency_key: str,
    conversation_id: str,
) -> dict:
    d = TOOL_BY_NAME[name]
    try:
        parsed: Any = d.args_model.model_validate(args)
        if name == "get_profile_context":
            return await service.profile_context(person_id)
        if name == "search_practices":
            return await service.search_practices(person_id, parsed)
        if name == TRAVEL_TOOL:
            return await service.travel_options(person_id, parsed)
        if name == "search_appointments":
            return await service.search_appointments(person_id, parsed)
        if name == "book_appointment":
            return await service.book(person_id, parsed, idempotency_key)
        if name == "cancel_appointment":
            return await service.cancel(person_id, parsed)
        if name == "save_profile_fact":
            return await service.save_fact(
                person_id,
                parsed,
                conversation_id=conversation_id,
                confirmation_reference=idempotency_key,
                idempotency_key=idempotency_key,
            )
    except AppointmentError as exc:
        return {"error": exc.code}
    except ValidationError:
        return {"error": "invalid_args"}
    except LookupError as exc:
        if not _unknown_person(exc):
            raise
        return {"error": "unknown_person"}
    return {"error": "unknown_tool"}


# --- graph -------------------------------------------------------------------------------


def build_lite_graph(
    service_factory: ServiceFactory,
    chat: BaseChatModel,
    enabled_tools: set[str],
    checkpointer: Any,
):
    """Compile the agent. Disabled tools are not bound and are refused if called anyway."""
    enabled = frozenset(enabled_tools)
    bound = [_structured_tool(d) for d in TOOL_DEFS if d.name in enabled]
    disabled = [d.name for d in TOOL_DEFS if d.name not in enabled]

    async def agent(state: LiteState) -> dict:
        messages = state["messages"]
        out: dict = {}
        lang = state.get("language")
        last_clear = state.get("last_clear_language")
        if lang is None or isinstance(messages[-1], HumanMessage):
            # per user message: input, last clear input, preferred_language fact, de
            preferred = (await _facts(service_factory(), state["person_id"])).get(
                "preferred_language"
            )
            lang, last_clear = choose_language(_last_human(messages), last_clear, preferred)
            out.update(language=lang, last_clear_language=last_clear)
        if "travel_consent" not in state:
            out["travel_consent"] = {}
        tone = state.get("tone") or "formal"
        prompt = [SystemMessage(system_prompt(lang, tone, disabled)), *messages]
        if not bound:
            reply = await chat.ainvoke(prompt)
        elif _rounds(messages) >= MAX_ROUNDS:
            reply = await chat.bind_tools(bound, tool_choice="none").ainvoke(prompt)
        else:
            reply = await chat.bind_tools(bound).ainvoke(prompt)
        if reply.tool_calls and (not bound or _rounds(messages) >= MAX_ROUNDS):
            # no more tool rounds: keep the text, drop the calls (no unanswered tool calls)
            reply = AIMessage(
                content=reply.content,
                id=reply.id,
                usage_metadata=reply.usage_metadata,
                response_metadata=reply.response_metadata,
            )
        out["messages"] = [reply]
        return out

    async def prepare(state: LiteState) -> dict:
        """All database reads for this round's confirmations happen here, once."""
        person = state["person_id"]
        lang = state.get("language") or "de"
        consent = state.get("travel_consent") or {}
        service = service_factory()
        calls = state["messages"][-1].tool_calls
        counts = Counter(c["id"] for c in calls)
        replies: list[ToolMessage] = []
        approved: dict[str, dict] = {}
        pending: list[dict] = []
        for call in calls:
            name, args, call_id = call["name"], call["args"], call["id"]
            if counts[call_id] > 1:  # ambiguous: none of the calls with this id runs
                replies.append(_tool_message(call_id, name, {"error": "duplicate_call_id"}))
                continue
            d = TOOL_BY_NAME.get(name)
            if d is None or name not in enabled:
                code = "unknown_tool" if d is None else "tool_disabled"
                replies.append(_tool_message(call_id, name, {"error": code}))
                continue
            try:
                d.args_model.model_validate(args)
            except ValidationError:
                replies.append(_tool_message(call_id, name, {"error": "invalid_args"}))
                continue
            if d.confirmation is None:
                approved[call_id] = args
                continue
            try:
                request = await _confirmation(service, person, name, args, consent, lang)
            except AppointmentError as exc:
                replies.append(_tool_message(call_id, name, {"error": exc.code}))
                continue
            except LookupError as exc:
                if not _unknown_person(exc):
                    raise
                replies.append(_tool_message(call_id, name, {"error": "unknown_person"}))
                continue
            if request is None:
                approved[call_id] = args
                continue
            summary, run_args, start = request
            pending.append(
                {
                    "call_id": call_id,
                    "tool": name,
                    "kind": d.confirmation,
                    "summary": summary,
                    "run_args": run_args,
                    "start": start,
                }
            )
        return {"messages": replies, "approved_calls": approved, "pending": pending}

    async def confirm(state: LiteState) -> dict:
        """Only the stored requests, no reads: a resume replays exactly what was shown."""
        consent = dict(state.get("travel_consent") or {})
        approved = dict(state.get("approved_calls") or {})
        replies: list[ToolMessage] = []
        for req in state.get("pending") or []:
            answer = interrupt(
                {
                    "tool": req["tool"],
                    "args": req["run_args"],
                    "kind": req["kind"],
                    "summary": req["summary"],
                    # identifies this confirmation (Interrupt.id is shared by all
                    # interrupts of one node run); the UI answers only the one it showed
                    "call_id": req["call_id"],
                }
            )
            if _approved(answer):
                approved[req["call_id"]] = req["run_args"]
                if req["start"] is not None:
                    consent[req["start"]] = True
            else:
                replies.append(
                    _tool_message(req["call_id"], req["tool"], {"status": "rejected_by_user"})
                )
        return {
            "messages": replies,
            "approved_calls": approved,
            "travel_consent": consent,
            "pending": [],
        }

    async def tools(state: LiteState, config: RunnableConfig) -> dict:
        messages = state["messages"]
        idx = max(i for i, m in enumerate(messages) if isinstance(m, AIMessage))
        call_msg = messages[idx]
        answered = {m.tool_call_id for m in messages[idx + 1 :] if isinstance(m, ToolMessage)}
        approved = state.get("approved_calls") or {}
        conversation_id = str(config.get("configurable", {}).get("thread_id", ""))
        service = service_factory()
        results: list[ToolMessage] = []
        for call in call_msg.tool_calls:
            call_id, name = call["id"], call["name"]
            if call_id in answered:
                continue
            if call_id not in approved:  # defence in depth: only approved calls run
                results.append(_tool_message(call_id, name, {"error": "not_confirmed"}))
                answered.add(call_id)
                continue
            # providers may reuse ids such as call_0 across turns: scope the key
            key = f"{conversation_id}:{call_id}"
            payload = await _execute(
                service, state["person_id"], name, approved[call_id], key, conversation_id
            )
            results.append(_tool_message(call_id, name, payload))
            answered.add(call_id)
        return {"messages": results, "approved_calls": {}}

    def route(state: LiteState) -> str:
        last = state["messages"][-1]
        return "prepare" if isinstance(last, AIMessage) and last.tool_calls else END

    g = StateGraph(LiteState)
    g.add_node("agent", agent)
    g.add_node("prepare", prepare)
    g.add_node("confirm", confirm)
    g.add_node("tools", tools)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route, {"prepare": "prepare", END: END})
    g.add_edge("prepare", "confirm")
    g.add_edge("confirm", "tools")
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=checkpointer)
