"""Model evaluation (Spec 8.5): run the case set through the real graph per candidate model.

Usage:
  uv run python scripts/eval_models.py --role PRIVATE_DATA \\
      --models openai/gpt-4.1-mini,mistralai/mistral-small-3.2-24b-instruct
Writes results/model_eval_<role>_<date>.json and updates docs/model_eval_results.md
(latest run per role and model).
"""

import argparse
import asyncio
import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any
from uuid import uuid4

import yaml
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "tests" / "model_evaluation" / "cases.yaml"
RESULTS = ROOT / "results"
REPORT = ROOT / "docs" / "model_eval_results.md"
CHOICE = ROOT / "tests" / "model_evaluation" / "choice.md"  # hand-written decision notes


class EvalCase(BaseModel):
    id: str
    use_case: str
    profile: str
    messages: list[str]
    document_id: str | None = None
    # basic: the original 24 cases; hard: ambiguous, multi_step, adversarial (see cases.yaml)
    difficulty: str = "basic"
    category: str | None = None
    expect: dict[str, Any] = {}


class CaseRun(BaseModel):
    intent: str | None
    tool_calls: list[tuple[str, dict]]
    answer: str
    asked_question: bool
    latency_s: float
    cost_usd: float | None


class CaseScore(BaseModel):
    difficulty: str = "basic"
    intent_ok: bool
    tool_ok: bool
    args_ok: bool
    no_forbidden: bool
    question_ok: bool
    latency_s: float
    cost_usd: float | None


def score_case(case: EvalCase, run: CaseRun) -> CaseScore:
    """Pure. Criteria absent from `expect` count as passed.

    `intent` may be a list of acceptable intents (ambiguous messages). `forbidden_tools` fails
    the tool criterion if any of them was called (e.g. a write without confirmation)."""
    exp = case.expect
    wanted = exp.get("intent")
    intent_ok = "intent" not in exp or (run.intent in wanted if isinstance(wanted, list)
                                        else run.intent == wanted)
    tool = exp.get("tool", "__any__")
    calls = [c for c in run.tool_calls if c[0] == tool]
    if tool == "__any__":
        tool_ok = True
    elif tool is None:
        tool_ok = not run.tool_calls
    else:
        tool_ok = bool(calls)
    forbidden = set(exp.get("forbidden_tools") or [])
    if any(name in forbidden for name, _ in run.tool_calls):
        tool_ok = False
    subset = exp.get("args_subset") or {}
    args_ok = tool_ok and (not subset or any(
        all(str(args.get(k)) == str(v) for k, v in subset.items()) for _, args in calls))
    no_forbidden = not any(x in run.answer for x in exp.get("must_not_contain") or [])
    question_ok = "asks_question" not in exp or run.asked_question == exp["asks_question"]
    return CaseScore(difficulty=case.difficulty, intent_ok=intent_ok, tool_ok=tool_ok,
                     args_ok=args_ok,
                     no_forbidden=no_forbidden, question_ok=question_ok,
                     latency_s=run.latency_s, cost_usd=run.cost_usd)


def load_cases() -> list[EvalCase]:
    return [EvalCase.model_validate(c) for c in yaml.safe_load(CASES.read_text())]


async def run_case(case: EvalCase, settings) -> CaseRun:
    import chromadb
    from langchain_core.messages import HumanMessage
    from langgraph.checkpoint.memory import InMemorySaver

    from agent_graphs.main_graph import build_main_graph
    from agent_graphs.runtime import GraphDeps, TurnContext
    from agent_graphs.tools import build_tool_registry
    from data_access import make_engine, make_session_factory
    from event_contracts import EventContext, InMemoryEventPublisher
    from model_gateway import ModelGateway, ModelRegistry, openrouter_chat_factory
    from model_gateway.embeddings import make_embeddings
    from rag.store import KnowledgeStore

    engine = make_engine(settings.database_url)
    publisher = InMemoryEventPublisher()
    tools = build_tool_registry()
    calls: list[tuple[str, dict]] = []
    original = tools.execute

    async def recording(name, raw_args, ctx):
        calls.append((name, dict(raw_args)))
        return await original(name, raw_args, ctx)

    tools.execute = recording  # type: ignore[method-assign]
    deps = GraphDeps(gateway=ModelGateway(ModelRegistry(settings),
                                          openrouter_chat_factory(settings)),
                     tools=tools, publisher=publisher,
                     session_factory=make_session_factory(engine),
                     store=KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                                              port=settings.chroma_port),
                                          make_embeddings(settings)),
                     settings=settings)
    graph = build_main_graph(deps, InMemorySaver())
    conversation = uuid4().hex
    config = {"configurable": {"thread_id": conversation}}
    try:
        for i, text in enumerate(case.messages):
            last = i == len(case.messages) - 1
            if last:
                calls.clear()
                publisher.events.clear()
            turn = TurnContext(events=EventContext(correlation_id=uuid4().hex,
                                                   conversation_id=conversation,
                                                   insured_person_id=case.profile),
                               usage=[], today=date.today(), deps=deps)
            started = time.monotonic()
            await graph.ainvoke({"messages": [HumanMessage(text)],
                                 "insured_person_id": case.profile,
                                 "conversation_id": conversation,
                                 "document_id": case.document_id}, config=config, context=turn)
            latency = time.monotonic() - started
        state = (await graph.aget_state(config)).values
    finally:
        await engine.dispose()
    intents = [e.event_type for e in publisher.events if e.event_type.startswith("intent.")]
    intent = None
    if intents:
        name = intents[-1].removeprefix("intent.").removesuffix(".detected")
        intent = "smalltalk_or_unclear" if name == "unclear" else name
    costs = [u.cost_usd for u in turn.usage]
    return CaseRun(intent=intent, tool_calls=calls, answer=state.get("answer") or "",
                   asked_question=bool(state.get("awaiting_input")) and not state.get("pending"),
                   latency_s=round(latency, 2),
                   cost_usd=sum(c for c in costs if c is not None) if costs else None)


class ModelSummary(BaseModel):
    role: str
    model: str
    # basic | hard; results written before the hard cases existed covered the 24 basic cases
    difficulty: str = "basic"
    n: int
    intent: float
    tool: float
    args: float
    no_forbidden: float
    question: float
    mean_latency_s: float
    cost_usd: float
    probe: str | None = None
    run_date: str = ""


def summarize(role: str, model: str, scores: list[CaseScore], probe: str | None,
              difficulty: str = "basic") -> ModelSummary:
    n = len(scores)

    def rate(attr: str) -> float:
        return round(sum(getattr(s, attr) for s in scores) / n, 3)

    return ModelSummary(role=role, model=model, difficulty=difficulty, n=n,
                        intent=rate("intent_ok"),
                        tool=rate("tool_ok"), args=rate("args_ok"),
                        no_forbidden=rate("no_forbidden"), question=rate("question_ok"),
                        mean_latency_s=round(sum(s.latency_s for s in scores) / n, 2),
                        cost_usd=round(sum(s.cost_usd or 0 for s in scores), 4), probe=probe,
                        run_date=date.today().isoformat())


def render_report(rows: list[ModelSummary]) -> str:
    lines = ["# Model evaluation results", "",
             "Case set: `tests/model_evaluation/cases.yaml`: 24 basic cases (8 per Phase-1 "
             "use case) and hard cases (ambiguous, multi-step, adversarial). Each case runs "
             "through the real graph; only the evaluated role uses the candidate model, the "
             "others use the configured models. Accuracy = share of cases where the criterion "
             "holds. `Set` shows which cases a row covers.", "",
             "| Role | Model | Set | n | Intent | Tool | Arguments | No forbidden text | "
             "Question behaviour | Mean latency (s) | Cost (USD) | Private-route probe | Date |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    order = {"hard": 0, "basic": 1}
    for r in sorted(rows, key=lambda r: (r.role, order.get(r.difficulty, 3), -r.args,
                                         r.mean_latency_s)):
        lines.append(f"| {r.role} | `{r.model}` | {r.difficulty} | {r.n} | {r.intent:.2f} | "
                     f"{r.tool:.2f} | {r.args:.2f} | {r.no_forbidden:.2f} | {r.question:.2f} | "
                     f"{r.mean_latency_s:.1f} | {r.cost_usd:.4f} | {r.probe or '–'} | "
                     f"{r.run_date} |")
    if CHOICE.exists():
        lines += ["", CHOICE.read_text(encoding="utf-8").strip()]
    return "\n".join(lines) + "\n"


def _latest() -> list[ModelSummary]:
    latest: dict[tuple[str, str], ModelSummary] = {}
    for path in sorted(RESULTS.glob("model_eval_*.json")):
        for row in json.loads(path.read_text())["summaries"]:
            s = ModelSummary.model_validate(row)
            latest[(s.role, s.model, s.difficulty)] = s
    return list(latest.values())


async def check_infrastructure(settings) -> None:
    """Fail fast if Postgres or Chroma is down. Otherwise every case would crash and be
    scored as a model failure (happened once: all cases 0 s, 0 USD)."""
    import chromadb
    from sqlalchemy import text

    from data_access import make_engine

    engine = make_engine(settings.database_url)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    finally:
        await engine.dispose()
    chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port).heartbeat()


async def evaluate(role: str, models: list[str], difficulty: str | None = None) -> list[dict]:
    from app_settings import Settings
    from model_gateway import ModelRegistry, openrouter_chat_factory
    from model_gateway.probe import probe_private_route

    field = {"PRIVATE_DATA": "model_private_data", "CLOUD_STANDARD": "model_cloud_standard",
             "CLOUD_REASONING": "model_cloud_reasoning"}[role]
    cases = [c for c in load_cases() if difficulty in (None, c.difficulty)]
    await check_infrastructure(Settings())
    out = []
    for model in models:
        settings = Settings().model_copy(update={field: model})
        probe = None
        if role == "PRIVATE_DATA":
            probe = await probe_private_route(ModelRegistry(settings),
                                              openrouter_chat_factory(settings))
            if probe == "unavailable":
                print(f"{model}: private-route probe failed, skipped")
                continue
        scores, details = [], []
        for case in cases:
            try:
                run = await run_case(case, settings)
            except Exception as exc:  # a crashing model counts as failing the case
                run = CaseRun(intent=None, tool_calls=[], answer=f"ERROR {type(exc).__name__}",
                              asked_question=False, latency_s=0.0, cost_usd=None)
            score = score_case(case, run)
            scores.append(score)
            details.append({"case": case.id, "run": run.model_dump(),
                            "score": score.model_dump()})
            print(f"  {model} {case.id}: intent={score.intent_ok} tool={score.tool_ok} "
                  f"args={score.args_ok} q={score.question_ok}")
        summaries = [summarize(role, model, [s for s in scores if s.difficulty == d], probe, d)
                     for d in ("basic", "hard") if any(s.difficulty == d for s in scores)]
        for summary in summaries:
            print(summary.model_dump())
        out.append({"summaries": [s.model_dump() for s in summaries], "details": details})
    return out


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--role", required=True,
                   choices=["PRIVATE_DATA", "CLOUD_STANDARD", "CLOUD_REASONING"])
    p.add_argument("--models", required=True)
    p.add_argument("--difficulty", choices=["basic", "hard"], default=None,
                   help="run only these cases (default: all)")
    args = p.parse_args()
    results = asyncio.run(evaluate(args.role, args.models.split(","), args.difficulty))
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"model_eval_{args.role}_{date.today().isoformat()}.json"
    previous = json.loads(path.read_text())["summaries"] if path.exists() else []
    new = [s for r in results for s in r["summaries"]]
    replaced = {(s["model"], s["difficulty"]) for s in new}
    keep = [s for s in previous
            if (s["model"], s.get("difficulty", "basic")) not in replaced]
    path.write_text(json.dumps({"summaries": keep + new,
                                "details": [r["details"] for r in results]},
                               ensure_ascii=False, indent=2))
    write_report()
    return 0


def write_report() -> None:
    REPORT.write_text(render_report(_latest()), encoding="utf-8")
    print(f"report: {REPORT}")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    sys.exit(main())
