"""Write the human review sheet for the RAGAs test sets (design 6.14, feedback).

    uv run python scripts/make_review_sheet.py                # → human_review.md (sample)
    uv run python scripts/make_review_sheet.py --handwritten  # → human_review_handwritten.md

Picks 8 legal and 7 care questions from the kept rows with a fixed seed, so the sample is
the same on every run and nobody picks the easy rows. The sample mixes rows that the model
already reviewed and rows that nobody reviewed; the sheet marks the former.
"""

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTSETS = ROOT / "tests" / "rag_evaluation"
SHEET = TESTSETS / "human_review.md"
HANDWRITTEN_SHEET = TESTSETS / "human_review_handwritten.md"
SAMPLE = {"legal_knowledge": 8, "care_knowledge": 7}
SEED = 20261218


def kept(collection: str) -> list[dict]:
    rows = [json.loads(line) for line in
            (TESTSETS / f"testset_{collection}.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    return [r for r in rows if r.get("keep", True)]


def excerpt(text: str, limit: int = 600) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + " …"


def handwritten() -> None:
    """All handwritten replacement questions, with full reference contexts."""
    out = ["# Human review of the handwritten replacement questions", "",
           "These questions replace generated rows that the review dropped (2026-12-18).",
           "Claude wrote them from the knowledge texts; the reference contexts are the exact",
           "Chroma chunks. Same checks as in `human_review.md` (A answerable, R reference",
           "correct, Q realistic). If a check fails, set `keep: false` or correct the row in",
           "the jsonl file; if all pass, set `reviewed: true`.", ""]
    for collection in SAMPLE:
        rows = [r for r in kept(collection) if r.get("synthesizer") == "handwritten"]
        out += [f"## {collection} ({len(rows)})", ""]
        for r in rows:
            out += [f"### {r['id']}", "", f"**Question:** {r['question']}", "",
                    f"**Reference answer:** {r['reference']}", "",
                    "**Reference context (full):**", "",
                    *[f"> {' '.join(c.split())}" for c in r["reference_contexts"]], "",
                    "- [ ] A answerable  - [ ] R reference correct  - [ ] Q realistic",
                    "- Note:", ""]
    HANDWRITTEN_SHEET.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {HANDWRITTEN_SHEET.relative_to(ROOT)}")


def main() -> None:
    rnd = random.Random(SEED)
    out = ["# Human review of the RAGAs test sets", "",
           "Feedback: the test sets were generated and reviewed by models. A person checks a",
           "random sample of 15 rows (fixed seed, `scripts/make_review_sheet.py`).", "",
           "**How:** for each row tick the three checks. If one fails, set `keep: false` for",
           "that id in `tests/rag_evaluation/testset_<collection>.jsonl` and give the reason in",
           "`review_note`. Then fill in the summary at the end and in `REVIEW.md`, and rerun",
           "`scripts/eval_rag.py` if rows were dropped.", "",
           "- **A – answerable:** the reference context really contains the answer.",
           "- **R – reference correct:** the reference answer is correct and complete enough.",
           "- **Q – realistic:** an insured person could ask this (not „laut dem Text …“).", ""]
    for collection, n in SAMPLE.items():
        rows = rnd.sample(kept(collection), n)
        out += [f"## {collection}", ""]
        for r in sorted(rows, key=lambda r: r["id"]):
            model = " (model-reviewed before)" if r.get("reviewed") else ""
            out += [f"### {r['id']}{model}", "",
                    f"**Question:** {r['question']}", "",
                    f"**Reference answer:** {r['reference']}", "",
                    "**Reference context (excerpt):**", "",
                    *[f"> {excerpt(c)}" for c in r["reference_contexts"]], "",
                    "- [ ] A answerable  - [ ] R reference correct  - [ ] Q realistic",
                    "- Note: ", ""]
    out += ["## Summary", "", "| Reviewer | Date | Rows checked | Rows dropped | Ids dropped |",
            "|---|---|---|---|---|", "|  |  | 15 |  |  |", ""]
    SHEET.write_text("\n".join(out), encoding="utf-8")
    print(f"wrote {SHEET.relative_to(ROOT)}")


if __name__ == "__main__":
    import sys

    handwritten() if "--handwritten" in sys.argv else main()
