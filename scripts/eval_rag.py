"""RAGAs evaluation of the RAG pipeline, with and without query translation.

Usage:
  uv run python scripts/eval_rag.py --collection legal_knowledge --limit 10 \\
      --variants with_qt,without_qt
Writes results/rag_eval_<collection>_<variant>_<date>.json and updates
docs/rag_eval_results.md from the latest result per (collection, variant).
"""

import argparse
import asyncio
import json
import sys
from datetime import date
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
REPORT = ROOT / "docs" / "rag_eval_results.md"
TESTSETS = ROOT / "tests" / "rag_evaluation"
INTERPRETATION = TESTSETS / "interpretation.md"  # hand-written reading of the latest run


class EvalSummary(BaseModel):
    collection: str
    variant: str
    n: int
    faithfulness: float
    answer_relevancy: float
    context_precision: float
    context_recall: float
    cost_usd: float | None
    run_date: str = ""


def render_report(results: list[EvalSummary]) -> str:
    rows = sorted(results, key=lambda r: (r.collection, r.variant))
    lines = [
        "# RAG evaluation results (RAGAs)", "",
        "Metrics: Faithfulness, Answer (Response) Relevancy, LLM Context Precision with "
        "reference, LLM Context Recall. Judge LLM: `CLOUD_STANDARD`. "
        "`with_qt` = with query translation (multi-query + step-back for legal), "
        "`without_qt` = the standalone question only.", "",
        "| Collection | Variant | n | Faithfulness | Answer relevancy | Context precision "
        "| Context recall | Cost (USD) | Date |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        cost = f"{r.cost_usd:.4f}" if r.cost_usd is not None else "–"
        lines.append(f"| {r.collection} | {r.variant} | {r.n} | {r.faithfulness:.2f} | "
                     f"{r.answer_relevancy:.2f} | {r.context_precision:.2f} | "
                     f"{r.context_recall:.2f} | {cost} | {r.run_date or '–'} |")
    return "\n".join(lines) + "\n"


def load_rows(collection: str, limit: int | None) -> list[dict]:
    path = TESTSETS / f"testset_{collection}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    rows = [r for r in rows if r.get("keep", True)]
    return rows[:limit] if limit else rows


async def _answers(collection: str, rows: list[dict], use_translation: bool) -> list[dict]:
    import chromadb

    from agent_graphs.runtime import GraphDeps, TurnContext
    from agent_graphs.tools import build_tool_registry
    from app_settings import get_settings
    from domain import UseCase
    from event_contracts import EventContext, InMemoryEventPublisher
    from model_gateway import ModelGateway, ModelRegistry, openrouter_chat_factory
    from model_gateway.embeddings import make_embeddings
    from rag.graph import RagRequest, run_rag
    from rag.store import KnowledgeStore

    settings = get_settings()
    store = KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                               port=settings.chroma_port),
                           make_embeddings(settings))
    deps = GraphDeps(gateway=ModelGateway(ModelRegistry(settings),
                                          openrouter_chat_factory(settings)),
                     tools=build_tool_registry(), publisher=InMemoryEventPublisher(),
                     session_factory=None, store=store, settings=settings)
    use_case = (UseCase.NOTICE_OBJECTION if collection == "legal_knowledge"
                else UseCase.CARE_GUIDANCE)
    out = []
    for row in rows:
        turn = TurnContext(events=EventContext(correlation_id=uuid4().hex,
                                               conversation_id="eval", insured_person_id=None),
                           usage=[], today=date.today(), deps=deps)
        res = await run_rag(turn, RagRequest(question=row["question"], history=[],
                                             collection=collection, use_case=use_case,
                                             use_translation=use_translation))
        out.append({"user_input": row["question"], "response": res.answer,
                    "retrieved_contexts": res.contexts or [""],
                    "reference": row["reference"], "status": res.status})
        print(f"  {res.status:12s} {row['question'][:70]}")
    return out


def load_ragas() -> dict:
    """ragas needs the compat shim installed before its first import."""
    from scripts.ragas_compat import install

    install()
    from ragas import EvaluationDataset, evaluate
    from ragas.embeddings import LangchainEmbeddingsWrapper
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import (
        Faithfulness,
        LLMContextPrecisionWithReference,
        LLMContextRecall,
        ResponseRelevancy,
    )
    from ragas.run_config import RunConfig

    return {"EvaluationDataset": EvaluationDataset, "evaluate": evaluate,
            "LangchainEmbeddingsWrapper": LangchainEmbeddingsWrapper,
            "LangchainLLMWrapper": LangchainLLMWrapper, "Faithfulness": Faithfulness,
            "ResponseRelevancy": ResponseRelevancy,
            "LLMContextPrecisionWithReference": LLMContextPrecisionWithReference,
            "LLMContextRecall": LLMContextRecall, "RunConfig": RunConfig}


def _score(samples: list[dict]) -> dict[str, float]:
    from app_settings import get_settings
    from model_gateway import ModelRegistry, ModelRole, openrouter_chat_factory
    from model_gateway.embeddings import make_embeddings

    r = load_ragas()
    settings = get_settings()
    judge = openrouter_chat_factory(settings)(ModelRegistry(settings).spec(
        ModelRole.CLOUD_STANDARD))
    dataset = r["EvaluationDataset"].from_list([
        {k: s[k] for k in ("user_input", "response", "retrieved_contexts", "reference")}
        for s in samples])
    result = r["evaluate"](
        dataset, metrics=[r["Faithfulness"](), r["ResponseRelevancy"](),
                          r["LLMContextPrecisionWithReference"](), r["LLMContextRecall"]()],
        llm=r["LangchainLLMWrapper"](judge),
        embeddings=r["LangchainEmbeddingsWrapper"](make_embeddings(settings)),
        run_config=r["RunConfig"](max_workers=4, timeout=180), show_progress=False)
    df = result.to_pandas()

    def mean(col: str) -> float:
        return float(df[col].dropna().mean()) if col in df and df[col].notna().any() else 0.0

    return {"faithfulness": mean("faithfulness"), "answer_relevancy": mean("answer_relevancy"),
            "context_precision": mean("llm_context_precision_with_reference"),
            "context_recall": mean("context_recall")}


def _latest_results() -> list[EvalSummary]:
    latest: dict[tuple[str, str], EvalSummary] = {}
    for path in sorted(RESULTS.glob("rag_eval_*.json")):
        s = EvalSummary.model_validate(json.loads(path.read_text())["summary"])
        latest[(s.collection, s.variant)] = s
    return list(latest.values())


def main() -> int:
    from app_settings import get_settings
    from infra.seed.ingest_knowledge import credit_used

    p = argparse.ArgumentParser()
    p.add_argument("--collection", required=True,
                   choices=["legal_knowledge", "care_knowledge"])
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--variants", default="with_qt,without_qt")
    args = p.parse_args()
    settings = get_settings()
    rows = load_rows(args.collection, args.limit)
    RESULTS.mkdir(exist_ok=True)
    for variant in args.variants.split(","):
        print(f"{args.collection} / {variant}: {len(rows)} questions")
        before = credit_used(settings)
        samples = asyncio.run(_answers(args.collection, rows, variant == "with_qt"))
        scores = _score(samples)
        after = credit_used(settings)
        cost = after - before if before is not None and after is not None else None
        summary = EvalSummary(collection=args.collection, variant=variant, n=len(samples),
                              cost_usd=cost, run_date=date.today().isoformat(), **scores)
        out = RESULTS / f"rag_eval_{args.collection}_{variant}_{date.today().isoformat()}.json"
        out.write_text(json.dumps({"summary": summary.model_dump(), "samples": samples},
                                  ensure_ascii=False, indent=2))
        print(summary.model_dump())
    write_report()
    return 0


def write_report() -> None:
    text = render_report(_latest_results())
    if INTERPRETATION.exists():
        text += "\n" + INTERPRETATION.read_text(encoding="utf-8").strip() + "\n"
    REPORT.write_text(text, encoding="utf-8")
    print(f"report: {REPORT}")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    sys.exit(main())
