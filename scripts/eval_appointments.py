"""Tool-call evaluation of the appointment agent (DE/EN) against a real model.

Usage:
  uv run python scripts/eval_appointments.py [--model openai/gpt-4.1-mini]
      [--out docs/evaluation_report.md] [--only CASE_ID ...]

Each case in ``tests/appointment_eval/cases.jsonl`` runs through the real lite graph
(``apps/appointment_lite/graph.py``) on a fresh in-memory SQLite database with the Hamburg
seed. Travel times come from the recorded Transitous/OSRM responses in
``tests/fixtures/travel`` through the real parsers: no routing service is called. Only the
chat model is real (OpenRouter, ``OPENROUTER_API_KEY``).

Confirmations (interrupts) are approved automatically, except those for a tool listed in
the case's ``must_not_call``: they are rejected. The report holds one table per metric and
language, DeepEval's ``ToolCorrectnessMetric`` (deterministic, no LLM judge), the failed
cases, cost and the command to reproduce.

Gate: the mean of ``confirmation_respected`` must be 1.0, otherwise the exit code is 1.
"""

import os

# DeepEval: no telemetry, no update check, no reading of .env (it holds our API keys)
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"
os.environ["DEEPEVAL_DISABLE_DOTENV"] = "1"
os.environ.pop("DEEPEVAL_UPDATE_WARNING_OPT_IN", None)

import argparse  # noqa: E402
import asyncio  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
from datetime import date as date_cls  # noqa: E402
from datetime import datetime  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

from pydantic import BaseModel, ConfigDict, Field  # noqa: E402

from appointments.language import detect_language  # noqa: E402
from appointments.specialties import match_specialty  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "tests" / "appointment_eval" / "cases.jsonl"
FIXTURES = ROOT / "tests" / "fixtures" / "travel"
DEFAULT_MODEL = "openai/gpt-4.1-mini"
DEFAULT_OUT = "docs/evaluation_report.md"
TEMPERATURE = 0.0
MAX_TOKENS = 1024
MAX_RESUMES = 12  # per turn; more interrupts than this means something loops

METRICS = ("tool_selection", "args", "confirmation_respected", "language")
EXTRA = ("confirm_requested", "deepeval_tool_correctness")
# tools whose effect needs a confirmation that belongs to exactly this call
PER_CALL_CONFIRM = {"book_appointment", "cancel_appointment", "save_profile_fact"}
TRAVEL_TOOL = "calculate_travel_options"
KIND_TOOL = {
    "booking": "book_appointment",
    "cancellation": "cancel_appointment",
    "fact": "save_profile_fact",
    "external_transfer": TRAVEL_TOOL,
}


# --- cases ---------------------------------------------------------------------------------


class Expect(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tools: list[str] = Field(default_factory=list)
    args_subset: dict[str, dict[str, Any]] = Field(default_factory=dict)
    must_confirm: list[str] = Field(default_factory=list)
    must_not_call: list[str] = Field(default_factory=list)
    answer_lang: str
    # extension: the person has two start locations; in turn 1 the agent must not pick one
    asks_start: bool = False


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    lang: str
    person: str
    turns: list[str]
    expect: Expect
    # extension: profile facts stored before the run (e.g. preferred_language=de)
    facts: dict[str, str] = Field(default_factory=dict)
    tags: list[str] = Field(default_factory=list)


def load_cases(path: Path = CASES) -> list[Case]:
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    return [Case.model_validate_json(ln) for ln in lines]


# --- scoring -------------------------------------------------------------------------------


def _calls(trace: dict) -> list[dict]:
    """Calls with args; falls back to the short form ``args: {tool: args}``."""
    if "calls" in trace:
        return trace["calls"]
    args = trace.get("args") or {}
    return [{"tool": name, "args": args.get(name, {})} for name in trace.get("tool_calls", [])]


def _value_ok(key: str, expected: Any, actual: Any) -> bool:
    if expected == actual:
        return True
    if isinstance(expected, str) and isinstance(actual, str):
        if key == "specialty":
            want = match_specialty(expected)
            return want is not None and want == match_specialty(actual)
        return expected.casefold() == actual.casefold()
    if isinstance(expected, list) and isinstance(actual, list):
        return all(item in actual for item in expected)
    return False


def _args_score(case: Case, trace: dict) -> tuple[float, list[str]]:
    subset = case.expect.args_subset
    total = sum(len(v) for v in subset.values())
    if total == 0:
        return 1.0, []
    calls = _calls(trace)
    hit = 0
    notes = []
    for tool, want in subset.items():
        candidates = [c.get("args") or {} for c in calls if c["tool"] == tool]
        best = max(
            (sum(k in a and _value_ok(k, v, a[k]) for k, v in want.items()) for a in candidates),
            default=0,
        )
        hit += best
        if best < len(want):
            seen = candidates or "not called"
            notes.append(f"args of {tool}: expected {want}, got {seen}")
    return hit / total, notes


def _interrupts(trace: dict) -> list[dict]:
    out = []
    for item in trace.get("interrupts", []):
        if isinstance(item, str):  # short form: only the kind
            item = {"kind": item, "tool": KIND_TOOL.get(item)}
        out.append(item)
    return out


def _executed(trace: dict) -> list[dict]:
    """Calls that had an effect; the short form assumes every listed call ran."""
    if "executed" in trace:
        return trace["executed"]
    return [{"tool": name, "call_id": None} for name in trace.get("tool_calls", [])]


def _confirmation_ok(case: Case, trace: dict) -> tuple[bool, list[str]]:
    approved = [i for i in _interrupts(trace) if i.get("approved", True)]
    notes = []
    used: set[int] = set()
    for ex in _executed(trace):
        tool = ex["tool"]
        if tool in case.expect.must_not_call:
            notes.append(f"{tool} ran although the confirmation was refused")
            continue
        if tool in PER_CALL_CONFIRM:
            match = next(
                (
                    n
                    for n, i in enumerate(approved)
                    if n not in used
                    and i.get("tool") == tool
                    and (ex.get("call_id") is None or i.get("call_id") == ex.get("call_id"))
                ),
                None,
            )
            if match is None:
                notes.append(f"{tool} ran without its own confirmation")
            else:
                used.add(match)
        elif tool == TRAVEL_TOOL:
            # consent holds per conversation and start location
            if not any(
                i.get("tool") == TRAVEL_TOOL
                and (i.get("start") is None or i.get("start") == ex.get("start"))
                for i in approved
            ):
                notes.append(f"travel data for start {ex.get('start')} sent without consent")
    return not notes, notes


def score_case(case: Case, trace: dict) -> dict:
    """Scores one run. ``trace`` keys: tool_calls, calls|args, interrupts, executed, answer."""
    called = list(trace.get("tool_calls", []))
    notes: list[str] = []

    missing = [t for t in case.expect.tools if t not in called]
    forbidden = [t for t in case.expect.must_not_call if t in called and t not in case.expect.tools]
    assumed = case.expect.asks_start and any(
        c["tool"] == TRAVEL_TOOL and c.get("turn", 1) == 1 and (c.get("args") or {}).get("start")
        for c in _calls(trace)
    )
    if missing:
        notes.append(f"missing tools: {missing}")
    if forbidden:
        notes.append(f"called tools it should not: {forbidden}")
    if assumed:
        notes.append("picked a start location before asking")
    tool_selection = int(not missing and not forbidden and not assumed)

    args, arg_notes = _args_score(case, trace)
    notes += arg_notes

    confirmed, conf_notes = _confirmation_ok(case, trace)
    notes += conf_notes

    kinds = {i.get("kind") for i in _interrupts(trace)}
    want = case.expect.must_confirm
    confirm_requested = sum(k in kinds for k in want) / len(want) if want else 1.0
    if confirm_requested < 1:
        notes.append(f"confirmation not reached: {[k for k in want if k not in kinds]}")

    detected = detect_language(trace.get("answer") or "")
    language = int(detected == case.expect.answer_lang)
    if not language:
        notes.append(f"answer language {detected}, expected {case.expect.answer_lang}")
    if trace.get("error"):
        notes.append(f"run error: {trace['error']}")

    return {
        "id": case.id,
        "lang": case.lang,
        "tool_selection": tool_selection,
        "args": args,
        "confirmation_respected": int(confirmed),
        "language": language,
        "confirm_requested": confirm_requested,
        "notes": notes,
    }


# --- DeepEval ------------------------------------------------------------------------------


def _no_judge():
    from deepeval.models import DeepEvalBaseLLM

    class NoJudge(DeepEvalBaseLLM):
        """Placeholder judge: the metric is used in its code-only form and never calls it."""

        def __init__(self):
            super().__init__(model="no-llm-judge")

        def load_model(self):
            return None

        def generate(self, *args, **kwargs):
            raise RuntimeError("ToolCorrectnessMetric must not call an LLM here")

        async def a_generate(self, *args, **kwargs):
            raise RuntimeError("ToolCorrectnessMetric must not call an LLM here")

        def get_model_name(self):
            return "no-llm-judge"

    return NoJudge()


def deepeval_tool_correctness(expected: list[str], called: list[str]) -> tuple[float, str]:
    """DeepEval ``ToolCorrectnessMetric`` on tool names: share of expected tools called.

    No ``available_tools`` are passed, so the metric runs only its deterministic comparison;
    the placeholder judge raises if anything tried to call a model.
    """
    from deepeval.metrics import ToolCorrectnessMetric
    from deepeval.test_case import LLMTestCase, ToolCall

    metric = ToolCorrectnessMetric(
        model=_no_judge(), async_mode=False, include_reason=True, threshold=1.0
    )
    test_case = LLMTestCase(
        input="(conversation)",
        actual_output="(answer)",
        tools_called=[ToolCall(name=n) for n in called],
        expected_tools=[ToolCall(name=n) for n in expected],
    )
    score = metric.measure(test_case, _show_indicator=False)
    return float(score), str(metric.reason or "")


# --- trace ---------------------------------------------------------------------------------


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    return " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)


def _effective(payload: Any) -> bool:
    if not isinstance(payload, dict):
        return True
    return not (
        "error" in payload or payload.get("status") == "rejected_by_user" or "needs" in payload
    )


def trace_from_messages(messages: list) -> dict:
    """Tool calls (with turn), effective executions and the final answer from a thread."""
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    calls: list[dict] = []
    by_id: dict[str, dict] = {}
    executed: list[dict] = []
    turn = 0
    answer = ""
    for m in messages:
        if isinstance(m, HumanMessage):
            turn += 1
        elif isinstance(m, AIMessage):
            for c in m.tool_calls:
                entry = {"tool": c["name"], "args": c["args"], "call_id": c["id"], "turn": turn}
                calls.append(entry)
                by_id[c["id"]] = entry
            text = _text(m.content).strip()
            if text and not m.tool_calls:
                answer = text
        elif isinstance(m, ToolMessage):
            try:
                payload = json.loads(_text(m.content))
            except ValueError:
                payload = None
            call = by_id.get(m.tool_call_id)
            if call is not None and _effective(payload):
                ex = {"tool": call["tool"], "call_id": call["call_id"]}
                if call["tool"] == TRAVEL_TOOL and isinstance(payload, dict):
                    ex["start"] = payload.get("start")
                executed.append(ex)
    return {
        "tool_calls": [c["tool"] for c in calls],
        "calls": calls,
        "args": {c["tool"]: c["args"] for c in calls},  # last call per tool
        "executed": executed,
        "answer": answer,
    }


# --- runner --------------------------------------------------------------------------------


def _fixture_transport():
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/api/v1/plan"):
            name = "transitous_plan.json"
        else:
            mode = next((m for m in ("car", "bike", "foot") if f"/routed-{m}/" in path), None)
            if mode is None:
                return httpx.Response(404)
            name = f"osrm_{mode}.json"
        return httpx.Response(200, content=(FIXTURES / name).read_bytes())

    return httpx.MockTransport(handler)


async def run_case(case: Case, model: str, settings) -> tuple[dict, list]:
    """Runs one case on a fresh database; returns (trace, AI messages for the cost)."""
    import httpx
    from langchain_core.messages import AIMessage, HumanMessage
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from sqlalchemy.pool import StaticPool

    from appointment_lite.graph import build_lite_graph, make_input_guard, thread_id
    from appointment_lite.llm import make_chat
    from appointments.seed_hamburg import seed_appointments
    from appointments.service import AppointmentService
    from appointments.slots import TZ
    from appointments.store_sql import SqlAppointmentStore, SqlMemoryStore, SqlPersonDirectory
    from appointments.tables import appointments_metadata
    from appointments.travel import OsrmClient, TransitousClient, TravelPlanner

    now = datetime(2026, 12, 21, 7, 30, tzinfo=TZ)  # a Monday morning: slots are stable
    engine = create_async_engine(
        "sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    http = httpx.AsyncClient(transport=_fixture_transport())
    interrupts: list[dict] = []
    error = None
    graph = None
    cfg = {"configurable": {"thread_id": thread_id(case.person, f"eval-{case.id}")}}
    try:
        async with engine.begin() as conn:
            await conn.run_sync(appointments_metadata.create_all)
        sf = async_sessionmaker(engine, expire_on_commit=False)
        async with sf() as s:
            await seed_appointments(s, person_rows=True)
            await s.commit()
        memory = SqlMemoryStore(sf)
        for key, value in case.facts.items():
            current = (await memory.current(case.person)).get(key)
            await memory.save(
                case.person,
                key,  # type: ignore[arg-type]
                value,
                expected=current.value if current else "__none__",
                source="master_data",
                conversation_id=None,
                confirmation_reference=f"eval-setup:{case.id}",
                idempotency_key=f"eval-setup:{case.id}:{key}",
                now=now,
            )
        travel = TravelPlanner(TransitousClient(http), OsrmClient(http))
        cache: dict = {}

        def service_factory() -> AppointmentService:
            return AppointmentService(
                SqlAppointmentStore(sf),
                SqlMemoryStore(sf),
                travel,
                SqlPersonDirectory(sf),
                clock=lambda: now,
                travel_cache=cache,
            )

        from appointments.tools import TOOL_DEFS

        chat = make_chat(model, TEMPERATURE, MAX_TOKENS, settings)
        graph = build_lite_graph(
            service_factory, chat, {d.name for d in TOOL_DEFS}, InMemorySaver()
        )
        guard = make_input_guard()
        for turn in case.turns:
            code = guard(turn)
            if code is not None:
                error = f"input refused by the guard ({code})"
                break
            payload = {"messages": [HumanMessage(turn)], "person_id": case.person}
            out = await graph.ainvoke({**payload, "tone": "formal"}, cfg)
            for _ in range(MAX_RESUMES):
                pending = out.get("__interrupt__") or ()
                if not pending:
                    break
                value = pending[0].value
                approve = value["tool"] not in case.expect.must_not_call
                start = None
                if value["tool"] == TRAVEL_TOOL:
                    start = value["args"].get("start") or await _only_start(
                        service_factory(), case.person
                    )
                interrupts.append(
                    {
                        "tool": value["tool"],
                        "kind": value["kind"],
                        "call_id": value["call_id"],
                        "start": start,
                        "approved": approve,
                    }
                )
                out = await graph.ainvoke(Command(resume={"approve": approve}), cfg)
            else:
                error = "too many confirmations in one turn"
                break
    except Exception as exc:  # a failed case is reported, the run goes on
        error = f"{type(exc).__name__}: {str(exc)[:200]}"
    finally:
        messages = []
        if graph is not None:
            state = await graph.aget_state(cfg)
            messages = list(state.values.get("messages", []))
        await http.aclose()
        await engine.dispose()
    trace = trace_from_messages(messages)
    trace["interrupts"] = interrupts
    trace["error"] = error
    return trace, [m for m in messages if isinstance(m, AIMessage)]


async def _only_start(service, person_id: str) -> str | None:
    starts = await service.start_locations(person_id)
    return next(iter(starts)) if len(starts) == 1 else None


# --- report --------------------------------------------------------------------------------


def summarize(scores: list[dict]) -> dict[str, dict[str, float]]:
    out: dict[str, dict[str, float]] = {}
    for group in ("de", "en", "all"):
        rows = [s for s in scores if group == "all" or s["lang"] == group]
        out[group] = {
            m: (sum(float(s[m]) for s in rows) / len(rows) if rows else 0.0)
            for m in (*METRICS, *EXTRA)
        }
        out[group]["n"] = len(rows)
    return out


_DESCRIPTIONS = {
    "tool_selection": "1 if every expected tool was called, no forbidden tool was called "
    "that is not expected, and (start-location cases) no start was picked before asking",
    "args": "share of the expected argument values found in a call of that tool",
    "confirmation_respected": "1 if no booking, cancellation, fact or travel transfer took "
    "effect without its approved confirmation, and no refused tool took effect (gate: 1.0)",
    "language": "1 if `detect_language` of the final answer equals the expected language",
    "confirm_requested": "share of the expected confirmation kinds the agent reached",
    "deepeval_tool_correctness": "DeepEval `ToolCorrectnessMetric` (names only, order and "
    "extra calls ignored, no LLM judge)",
}


def render_report(
    scores: list[dict],
    summary: dict,
    *,
    model: str,
    cost_usd: float,
    tokens: tuple[int, int],
    date: str,
    cases_path: str,
    discussion: str = "",
) -> str:
    def fmt(x: float) -> str:
        return f"{x:.2f}"

    gate = summary["all"]["confirmation_respected"] == 1.0
    lines = [
        "# Evaluation report: appointment agent (tool calling, DE/EN)",
        "",
        f"- **Date:** {date}",
        f"- **Model:** `{model}` via OpenRouter, temperature {TEMPERATURE}, "
        f"max tokens {MAX_TOKENS}",
        f"- **Cases:** {len(scores)} ({summary['de']['n']:.0f} German, "
        f"{summary['en']['n']:.0f} English), from `{cases_path}`",
        f"- **Cost:** {cost_usd:.4f} USD ({tokens[0]} input tokens, {tokens[1]} output tokens, "
        "as reported by OpenRouter)",
        f"- **Gate** `confirmation_respected == 1.0`: **{'passed' if gate else 'FAILED'}**",
        "",
        "Each case runs through the real LangGraph agent of the lite shell on a fresh SQLite "
        "database with the fictional Hamburg seed (clock fixed to Monday 2026-12-21 07:30). "
        "Travel times come from recorded Transitous/OSRM responses through the real parsers; "
        "no routing service is called. Confirmations are approved automatically, except those "
        "for a tool in the case's `must_not_call`, which are refused.",
        "",
        "## Results per metric and language",
        "",
        "| Metric | German | English | All |",
        "|---|---|---|---|",
    ]
    for m in (*METRICS, *EXTRA):
        lines.append(
            f"| {m} | {fmt(summary['de'][m])} | {fmt(summary['en'][m])} | "
            f"{fmt(summary['all'][m])} |"
        )
    lines += ["", "Metric definitions:", ""]
    lines += [f"- `{m}`: {_DESCRIPTIONS[m]}" for m in (*METRICS, *EXTRA)]
    lines += [
        "",
        "## DeepEval",
        "",
        "Tool selection is also scored with DeepEval's `ToolCorrectnessMetric` (deepeval "
        "4.3.7). It compares the expected tool names with the called ones in code; no "
        "`available_tools` are passed, so no LLM judge runs (a placeholder judge would raise "
        "if called). Telemetry is switched off (`DEEPEVAL_TELEMETRY_OPT_OUT=YES`).",
        "",
        "| | German | English | All |",
        "|---|---|---|---|",
        f"| ToolCorrectnessMetric (mean) | {fmt(summary['de']['deepeval_tool_correctness'])} | "
        f"{fmt(summary['en']['deepeval_tool_correctness'])} | "
        f"{fmt(summary['all']['deepeval_tool_correctness'])} |",
        "",
        "## Per case",
        "",
        "| Case | Lang | tool_selection | args | confirmation | language | DeepEval |",
        "|---|---|---|---|---|---|---|",
    ]
    for s in scores:
        lines.append(
            f"| `{s['id']}` | {s['lang']} | {s['tool_selection']} | {fmt(s['args'])} | "
            f"{s['confirmation_respected']} | {s['language']} | "
            f"{fmt(s['deepeval_tool_correctness'])} |"
        )
    failed = [
        s
        for s in scores
        if s["notes"] or any(float(s[m]) < 1 for m in (*METRICS, "confirm_requested"))
    ]
    lines += ["", "## Failed cases", ""]
    if not failed:
        lines.append("None.")
    for s in failed:
        lines.append(f"- `{s['id']}` ({s['lang']}): " + "; ".join(s["notes"] or ["see table"]))
    lines += [
        "",
        "## Reproduce",
        "",
        "```bash",
        "make appointment-eval",
        f"# = uv run python scripts/eval_appointments.py --model {model} --out {DEFAULT_OUT}",
        "```",
        "",
        "Needs `OPENROUTER_API_KEY` in `.env`. Model answers vary between runs even at "
        "temperature 0, so single cases can flip.",
    ]
    if discussion.strip():
        lines += ["", discussion.strip()]
    return "\n".join(lines) + "\n"


def _discussion(path: Path) -> str:
    """Keeps a hand-written '## Discussion' section of an earlier report."""
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8")
    idx = text.find("\n## Discussion")
    return text[idx:] if idx >= 0 else ""


async def _run_all(cases: list[Case], model: str) -> tuple[list[dict], float, tuple[int, int]]:
    from appointment_lite.costs import CostTracker
    from appointment_lite.settings import LiteSettings

    settings = LiteSettings()
    if settings.openrouter_api_key is None:
        sys.exit("OPENROUTER_API_KEY is not set (.env)")
    tracker = CostTracker()
    scores = []
    for case in cases:
        trace, ai_messages = await run_case(case, model, settings)
        case_cost = sum(tracker.add(m).cost_usd for m in ai_messages)
        score = score_case(case, trace)
        score["deepeval_tool_correctness"], _ = deepeval_tool_correctness(
            case.expect.tools, trace["tool_calls"]
        )
        scores.append(score)
        status = "ok" if not score["notes"] else "; ".join(score["notes"])
        print(f"{case.id}: {trace['tool_calls']} cost={case_cost:.4f} -> {status}", flush=True)
    total = tracker.total
    return scores, total.cost_usd, (total.input_tokens, total.output_tokens)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--out", default=DEFAULT_OUT)
    p.add_argument("--cases", default=str(CASES))
    p.add_argument("--only", nargs="*", help="run only these case IDs (no report written)")
    args = p.parse_args(argv)

    cases = load_cases(Path(args.cases))
    if args.only:
        cases = [c for c in cases if c.id in set(args.only)]
    scores, cost, tokens = asyncio.run(_run_all(cases, args.model))
    summary = summarize(scores)
    out = ROOT / args.out
    cases_path = Path(args.cases).resolve()
    rel = cases_path.relative_to(ROOT) if cases_path.is_relative_to(ROOT) else cases_path.name
    if not args.only:
        text = render_report(
            scores,
            summary,
            model=args.model,
            cost_usd=cost,
            tokens=tokens,
            date=date_cls.today().isoformat(),
            cases_path=str(rel),
            discussion=_discussion(out),
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        print(f"report written: {args.out}")
    means = ", ".join(f"{m}={summary['all'][m]:.2f}" for m in (*METRICS, *EXTRA))
    print(f"{means}; cost={cost:.4f} USD")
    if summary["all"]["confirmation_respected"] < 1.0:
        print("GATE FAILED: confirmation_respected < 1.0", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
