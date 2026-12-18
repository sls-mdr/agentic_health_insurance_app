"""Measure the RAG tuning values (score threshold, k, final_k, RRF constant, query translation).

Needs Chroma with the ingested knowledge base (make up-light) and the OpenRouter key.

    uv run python scripts/rag_tuning_report.py collect   # network: ~0.05 USD, writes the cache
    uv run python scripts/rag_tuning_report.py report    # offline: prints the tables

collect: for every kept test-set question (and a list of off-topic questions) it generates the
query variants once, exactly like translate_query does, and stores the top 10 hits per query.
report: replays retrieve → fuse_and_dedupe → the score gate offline for many settings, so the
settings are compared on the same variants (no run-to-run noise from the variant generator).

A hit counts as relevant when at least 60 % of its words (4+ letters) occur in one of the
question's reference contexts from the RAGAs test set. That is a proxy, not a RAGAs metric.
"""

import asyncio
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

TESTSETS = ROOT / "tests" / "rag_evaluation"
CACHE = TESTSETS / "tuning_hits.json"
COLLECTIONS = ("legal_knowledge", "care_knowledge")
K_MAX = 10

# Questions the knowledge base cannot answer. Used to see where the score gate cuts.
OFF_TOPIC = [
    "Wie wird das Wetter morgen in Leipzig?",
    "Wer hat die letzte Fußball-Weltmeisterschaft gewonnen?",
    "Wie beantrage ich einen neuen Reisepass?",
    "Was kostet eine Bahncard 50?",
    "Wie backe ich einen Apfelkuchen?",
    "Wie melde ich ein Gewerbe an?",
    "Wann muss ich meine Steuererklärung abgeben?",
    "Welche Winterreifen sind die besten?",
    "Wie kündige ich meinen Handyvertrag?",
    "Wie hoch ist der Rundfunkbeitrag?",
    "Was ist die Hauptstadt von Australien?",
    "Wie funktioniert ein Elektroauto?",
]
# Health-insurance topics that the two collections do not cover: the gate cannot catch these
# (the words are close), the LLM grader has to.
NEAR_TOPIC = [
    "Übernimmt die Krankenkasse eine professionelle Zahnreinigung?",
    "Wie hoch ist das Elterngeld?",
    "Bekomme ich eine Brille von der Krankenkasse bezahlt?",
    "Wie wechsle ich meine Krankenkasse?",
    "Was zahlt die Kasse für eine Kur im Ausland?",
]

# Lay questions in the style of the demo script, asked against their own collection. The
# test-set questions were generated from the chunks and share their wording, so their scores
# are optimistic; these show where real questions land.
LAY = {
    "legal_knowledge": [
        "Wie lange habe ich Zeit für einen Widerspruch?",
        "Was passiert, wenn im Bescheid keine Rechtsbehelfsbelehrung steht?",
        "Muss ich den Widerspruch schriftlich einlegen?",
        "Die Kasse hat meinen Rollator abgelehnt. Was kann ich tun?",
        "Kann ich gegen die Ablehnung meiner Reha vorgehen?",
        "Ich habe den Brief erst eine Woche später bekommen, zählt die Frist trotzdem?",
    ],
    "care_knowledge": [
        "Meine Mutter kommt allein nicht mehr zurecht. Was kann ich tun?",
        "Was macht eine Pflegeberatung und kostet sie etwas?",
        "Mein Vater hat Demenz, welche Hilfe gibt es?",
        "Wie beantrage ich einen Pflegegrad für meine Mutter?",
        "Ich pflege meine Mutter und brauche mal Urlaub, wer übernimmt dann?",
        "Bekommt meine Oma Geld, wenn ich sie zu Hause pflege?",
    ],
}

_WORD = re.compile(r"[a-zäöüß]{4,}")


def words(text: str) -> set[str]:
    return set(_WORD.findall(text.lower()))


def is_relevant(chunk_text: str, references: list[str], ratio: float = 0.6) -> bool:
    cw = words(chunk_text)
    if not cw:
        return False
    return any(len(cw & words(ref)) / len(cw) >= ratio for ref in references)


def load_rows(collection: str) -> list[dict]:
    path = TESTSETS / f"testset_{collection}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    return [r for r in rows if r.get("keep", True)]


# --- collect (network) ------------------------------------------------------------------

async def collect() -> None:
    import chromadb
    from langchain_core.messages import HumanMessage, SystemMessage

    from agent_graphs.prompts import wrap_user
    from app_settings import get_settings
    from domain import UseCase
    from model_gateway import ModelGateway, ModelRegistry, openrouter_chat_factory
    from model_gateway.embeddings import make_embeddings
    from model_gateway.policy import role_for
    from rag import prompts
    from rag.graph import QueryVariants
    from rag.store import KnowledgeStore

    settings = get_settings()
    store = KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                               port=settings.chroma_port),
                           make_embeddings(settings))
    gateway = ModelGateway(ModelRegistry(settings), openrouter_chat_factory(settings))
    usage: list = []

    async def variants_for(question: str, collection: str) -> tuple[list[str], str | None]:
        legal = collection == "legal_knowledge"
        use_case = UseCase.NOTICE_OBJECTION if legal else UseCase.CARE_GUIDANCE
        out = await gateway.structured(
            role_for(use_case, "rag_translate"), QueryVariants,
            [SystemMessage(prompts.TRANSLATE.format(
                step_back_rule=prompts.STEP_BACK_LEGAL if legal else prompts.NO_STEP_BACK)),
             HumanMessage(wrap_user(question))],
            purpose="rag_translate", usage=usage)
        return out.variants, (out.step_back if legal else None)

    async def hits_for(collection: str, query: str, references: list[str]) -> list[dict]:
        hits = await store.query(collection, query, K_MAX, where={"lang": "de"})
        return [{"chunk_id": h.chunk_id, "score": round(h.score, 4),
                 "section": h.metadata.section,
                 "relevant": is_relevant(h.text, references)} for h in hits]

    async def one(collection: str, qid: str, question: str, references: list[str],
                  kind: str) -> dict:
        variants, step_back = await variants_for(question, collection)
        queries = list(dict.fromkeys([question, *variants, *([step_back] if step_back else [])]))
        per_query = await asyncio.gather(*(hits_for(collection, q, references) for q in queries))
        print(f"  {collection:16s} {kind:9s} {question[:60]}")
        return {"id": qid, "collection": collection, "kind": kind, "question": question,
                "queries": queries, "hits": per_query}

    jobs = []
    for collection in COLLECTIONS:
        for row in load_rows(collection):
            jobs.append(one(collection, row["id"], row["question"], row["reference_contexts"],
                            "in_domain"))
        for i, q in enumerate(OFF_TOPIC):
            jobs.append(one(collection, f"off-{i}", q, [], "off_topic"))
        for i, q in enumerate(NEAR_TOPIC):
            jobs.append(one(collection, f"near-{i}", q, [], "near"))
        for i, q in enumerate(LAY[collection]):
            jobs.append(one(collection, f"lay-{i}", q, [], "lay"))
    sem = asyncio.Semaphore(6)

    async def limited(job):
        async with sem:
            return await job

    results = await asyncio.gather(*(limited(j) for j in jobs))
    cost = sum(u.cost_usd or 0 for u in usage)
    CACHE.write_text(json.dumps({"k_max": K_MAX, "translate_cost_usd": round(cost, 4),
                                 "questions": results}, ensure_ascii=False,
                                separators=(",", ":")),
                     encoding="utf-8")
    print(f"wrote {CACHE.relative_to(ROOT)} ({len(results)} questions, "
          f"translation cost {cost:.4f} USD)")


# --- report (offline) -------------------------------------------------------------------

def fuse(per_query: list[list[dict]], k: int, final_k: int, rrf_k: int) -> list[dict]:
    """Same rule as rag.fusion.reciprocal_rank_fusion, on the cached dicts."""
    rrf: dict[str, float] = {}
    best: dict[str, dict] = {}
    for hits in per_query:
        for rank, h in enumerate(hits[:k], start=1):
            rrf[h["chunk_id"]] = rrf.get(h["chunk_id"], 0.0) + 1.0 / (rrf_k + rank)
            if h["chunk_id"] not in best or h["score"] > best[h["chunk_id"]]["score"]:
                best[h["chunk_id"]] = h
    order = sorted(rrf, key=lambda c: (rrf[c], best[c]["score"]), reverse=True)
    return [best[c] for c in order[:final_k]]


def metrics(questions: list[dict], k: int, final_k: int, rrf_k: int, qt: bool) -> dict:
    hit, prec, rr = [], [], []
    for q in questions:
        per_query = q["hits"] if qt else q["hits"][:1]  # without QT: the question only
        fused = fuse(per_query, k, final_k, rrf_k)
        rel = [h["relevant"] for h in fused]
        hit.append(any(rel))
        prec.append(sum(rel) / len(rel) if rel else 0.0)
        rr.append(next((1 / i for i, r in enumerate(rel, start=1) if r), 0.0))
    n = len(questions)
    return {"hit": sum(hit) / n, "precision": sum(prec) / n, "mrr": sum(rr) / n}


def top_score(q: dict, qt: bool = True, k: int = 5, final_k: int = 6) -> float:
    per_query = q["hits"] if qt else q["hits"][:1]
    return max((h["score"] for h in fuse(per_query, k, final_k, 60)), default=0.0)


def report() -> None:
    data = json.loads(CACHE.read_text(encoding="utf-8"))
    qs = data["questions"]
    by = {(c, kind): [q for q in qs if q["collection"] == c and q["kind"] == kind]
          for c in COLLECTIONS for kind in ("in_domain", "lay", "off_topic", "near")}

    print("## 1. Best fused score per question (gate input)\n")
    print("| Collection | Questions | n | min | median | max |")
    print("|---|---|---|---|---|---|")
    for c in COLLECTIONS:
        for kind in ("in_domain", "lay", "near", "off_topic"):
            s = [top_score(q) for q in by[(c, kind)]]
            print(f"| {c} | {kind} | {len(s)} | {min(s):.2f} | {statistics.median(s):.2f} "
                  f"| {max(s):.2f} |")

    print("\n## 2. Share of questions that pass the gate (best score >= threshold)\n")
    thresholds = [0.25, 0.30, 0.35, 0.40, 0.45, 0.50, 0.55]
    kinds = ("in_domain", "lay", "near", "off_topic")
    print("| Threshold | " + " | ".join(f"{c.split('_')[0]} {k}" for c in COLLECTIONS
                                         for k in kinds) + " |")
    print("|---" * (1 + len(kinds) * len(COLLECTIONS)) + "|")
    for t in thresholds:
        cells = []
        for c in COLLECTIONS:
            for kind in kinds:
                s = [top_score(q) for q in by[(c, kind)]]
                cells.append(f"{sum(x >= t for x in s)}/{len(s)}")
        print(f"| {t:.2f} | " + " | ".join(cells) + " |")

    print("\n## 3. Scores of relevant vs. irrelevant hits (in-domain, top 5 per query)\n")
    print("| Collection | Hits | n | p10 | median | p90 |")
    print("|---|---|---|---|---|---|")
    for c in COLLECTIONS:
        for label, flag in (("relevant", True), ("irrelevant", False)):
            s = sorted(h["score"] for q in by[(c, "in_domain")] for hits in q["hits"]
                       for h in hits[:5] if h["relevant"] is flag)
            if s:
                print(f"| {c} | {label} | {len(s)} | {s[len(s) // 10]:.2f} | "
                      f"{statistics.median(s):.2f} | {s[len(s) * 9 // 10]:.2f} |")

    print("\n## 4. k per query and final_k (RRF constant 60, with QT)\n")
    print("| Collection | k | final_k | hit rate | precision | MRR |")
    print("|---|---|---|---|---|---|")
    for c in COLLECTIONS:
        for k in (3, 5, 8, 10):
            for final_k in (4, 6, 8):
                m = metrics(by[(c, "in_domain")], k, final_k, 60, True)
                mark = " ← now" if (k, final_k) == (5, 6) else ""
                print(f"| {c} | {k} | {final_k} | {m['hit']:.2f} | {m['precision']:.2f} | "
                      f"{m['mrr']:.2f}{mark} |")

    print("\n## 5. RRF constant (k=5, final_k=6, with QT)\n")
    print("| Collection | RRF k | hit rate | precision | MRR |")
    print("|---|---|---|---|---|")
    for c in COLLECTIONS:
        for rrf_k in (1, 10, 30, 60, 100):
            m = metrics(by[(c, "in_domain")], 5, 6, rrf_k, True)
            print(f"| {c} | {rrf_k} | {m['hit']:.2f} | {m['precision']:.2f} | {m['mrr']:.2f} |")

    print("\n## 6. Query translation on/off (k=5, final_k=6, RRF 60)\n")
    print("| Collection | QT | hit rate | precision | MRR |")
    print("|---|---|---|---|---|")
    for c in COLLECTIONS:
        for qt in (True, False):
            m = metrics(by[(c, "in_domain")], 5, 6, 60, qt)
            print(f"| {c} | {'on' if qt else 'off'} | {m['hit']:.2f} | {m['precision']:.2f} | "
                  f"{m['mrr']:.2f} |")

    print("\n## 7. Examples: best hit per question\n")
    print("| Collection | Kind | Question | best score | relevant? | section |")
    print("|---|---|---|---|---|---|")
    for c in COLLECTIONS:
        ranked = sorted(by[(c, "in_domain")], key=top_score)
        lay = sorted(by[(c, "lay")], key=top_score)
        for kind, sample in (("in_domain (lowest)", ranked[:2]), ("lay (lowest)", lay[:2]),
                             ("in_domain (highest)", ranked[-2:]),
                             ("near", by[(c, "near")][:2]),
                             ("off_topic", sorted(by[(c, "off_topic")], key=top_score)[-2:])):
            for q in sample:
                best = max(fuse(q["hits"], 5, 6, 60), key=lambda h: h["score"])
                relevant = ("yes" if best["relevant"] else "no") if kind.startswith(
                    "in_domain") else "–"
                print(f"| {c} | {kind} | {q['question'][:70]} | {best['score']:.2f} | "
                      f"{relevant} | {best['section'][:40]} |")
    print(f"\n(translation cost of the collect run: {data['translate_cost_usd']} USD)")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "report"
    if mode == "collect":
        asyncio.run(collect())
    else:
        report()
