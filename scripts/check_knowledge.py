"""Is the knowledge base still current? Recurring check (make knowledge-check, weekly in CI).

1. upstream   every law and BMG page is fetched again and rendered exactly like
              scripts/fetch_knowledge.py does; the result is compared with the stored file
2. inventory  every entry in sources.yaml has a file, every file has an entry
3. leaflets   hand-written leaflets need a review when their `review_after` date has passed
              or when a fetched source of the same collection changed (amounts, deadlines)
4. testsets   every line of a kept reference context must still occur in the collection;
              otherwise RAGAs compares answers with text the knowledge base no longer has

--update writes the changed and missing upstream texts (as_of = today). Unchanged files are
not touched, so as_of says when our copy of the text last changed. Afterwards
`make knowledge-ingest` embeds only the changed chunks (content hash, see rag.store).

Exit code: 0 current, 1 action needed, 2 a source could not be fetched.
Usage: uv run python scripts/check_knowledge.py [--update] [--report FILE]
"""

import argparse
import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.fetch_knowledge import (  # noqa: E402
    KNOWLEDGE,
    fetch,
    http_client,
    load_sources,
    write_source,
)

TESTSETS = ROOT / "tests" / "rag_evaluation"
_HOP = re.compile(r"^<\d+-hop>\s*")  # RAGAs prefixes multi-hop contexts with this marker
_WS = re.compile(r"\s+")

# kind → wording in the report; every finding needs action
KINDS = {
    "changed": "Text an der Quelle geändert",
    "missing_file": "Quelle ohne Datei",
    "orphan_file": "Datei ohne Eintrag in sources.yaml",
    "fetch_failed": "Quelle nicht abrufbar (aufgehoben oder umgezogen?)",
    "leaflet_review": "Merkblatt prüfen",
    "testset_drift": "Testfrage verweist auf Text, den es nicht mehr gibt",
}


@dataclass
class Finding:
    kind: str
    source: str
    detail: str


@dataclass
class Report:
    findings: list[Finding] = field(default_factory=list)
    checked: int = 0
    updated: list[str] = field(default_factory=list)

    def add(self, kind: str, source: str, detail: str) -> None:
        self.findings.append(Finding(kind, source, detail))

    def of(self, kind: str) -> list[Finding]:
        return [f for f in self.findings if f.kind == kind]

    @property
    def exit_code(self) -> int:
        if self.of("fetch_failed"):
            return 2
        return 1 if self.findings else 0

    def markdown(self) -> str:
        lines = [f"# Wissensbasis-Prüfung {date.today().isoformat()}", "",
                 f"{self.checked} Quellen an der Quelle verglichen."]
        if self.updated:
            lines += ["", "Aktualisiert: " + ", ".join(f"`{s}`" for s in self.updated)]
        if not self.findings:
            return "\n".join([*lines, "", "Alles aktuell."]) + "\n"
        lines += ["", "| Befund | Quelle | Detail |", "|---|---|---|"]
        lines += [f"| {KINDS[f.kind]} | `{f.source}` | {f.detail} |" for f in self.findings]
        return "\n".join(lines) + "\n"


def _squash(text: str) -> str:
    """Whitespace-free form: a re-fetch that only moves list items to new lines is no change."""
    return _WS.sub("", text)


def _first_difference(old: str, new: str) -> str:
    old_lines, new_lines = old.splitlines(), new.splitlines()
    for i, (a, b) in enumerate(zip(old_lines, new_lines)):
        if a != b:
            return f"Zeile {i + 1}: „{b.strip()[:70]}“"
    return f"{len(old_lines)} → {len(new_lines)} Zeilen"


def check_upstream(sources: list[dict], get: Callable[[dict], tuple[str, str]],
                   report: Report, update: bool) -> None:
    for s in sources:
        if s["doc_type"] == "leaflet":
            continue
        target = KNOWLEDGE / s["collection"] / f"{s['source']}.md"
        try:
            md, title = get(s)
        except httpx.HTTPError as exc:
            report.add("fetch_failed", s["source"], f"{s['url']}: {exc}")
            continue
        report.checked += 1
        if not target.exists():
            report.add("missing_file", s["source"], "neu in sources.yaml")
        elif target.read_text(encoding="utf-8") != md:
            report.add("changed", s["source"],
                       _first_difference(target.read_text(encoding="utf-8"), md))
        else:
            continue
        if update:
            write_source(s, md, title)
            report.updated.append(s["source"])


def check_inventory(sources: list[dict], report: Report) -> None:
    listed = {(s["collection"], s["source"]) for s in sources}
    for s in sources:
        if s["doc_type"] == "leaflet" and not (
                KNOWLEDGE / s["collection"] / f"{s['source']}.md").exists():
            report.add("missing_file", s["source"], "Merkblatt fehlt")
    for md in sorted(KNOWLEDGE.glob("*/*.md")):
        if (md.parent.name, md.stem) not in listed:
            report.add("orphan_file", md.stem, str(md.relative_to(ROOT)))


def check_leaflets(sources: list[dict], report: Report, today: date) -> None:
    changed = {f.source for f in report.of("changed")}
    changed_in = {s["collection"] for s in sources if s["source"] in changed}
    for s in sources:
        if s["doc_type"] != "leaflet":
            continue
        meta_path = KNOWLEDGE / s["collection"] / f"{s['source']}.meta.yaml"
        if not meta_path.exists():
            continue
        review_after = yaml.safe_load(meta_path.read_text(encoding="utf-8")).get("review_after")
        if review_after is None:
            report.add("leaflet_review", s["source"], "kein review_after gesetzt")
        elif date.fromisoformat(str(review_after)) < today:
            report.add("leaflet_review", s["source"], f"review_after {review_after} überschritten")
        elif s["collection"] in changed_in:
            report.add("leaflet_review", s["source"],
                       "eine Quelle derselben Sammlung hat sich geändert")


def check_testsets(report: Report, collections: list[str]) -> None:
    for collection in collections:
        path = TESTSETS / f"testset_{collection}.jsonl"
        if not path.exists():
            continue
        corpus = "|".join(_squash(md.read_text(encoding="utf-8"))
                          for md in sorted((KNOWLEDGE / collection).glob("*.md")))
        for raw in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(raw)
            if row.get("keep") is False:
                continue
            missing = [line for ctx in row["reference_contexts"]
                       for line in _HOP.sub("", ctx).splitlines()
                       if line.strip() and _squash(line) not in corpus]
            if missing:
                report.add("testset_drift", row["id"], f"„{missing[0].strip()[:70]}“")


def run(update: bool, get: Callable[[dict], tuple[str, str]],
        today: date | None = None) -> Report:
    sources = load_sources()
    report = Report()
    check_upstream(sources, get, report, update)
    check_inventory(sources, report)
    check_leaflets(sources, report, today or date.today())
    check_testsets(report, sorted({s["collection"] for s in sources}))
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--update", action="store_true",
                        help="write changed and missing upstream texts")
    parser.add_argument("--report", type=Path, help="also write the report as Markdown")
    args = parser.parse_args()
    with http_client() as client:
        report = run(args.update, lambda s: fetch(client, s))
    text = report.markdown()
    print(text)
    if args.report:
        args.report.write_text(text, encoding="utf-8")
    if report.updated:
        print("Next: make knowledge-ingest (embeds only the changed chunks)")
    return report.exit_code


if __name__ == "__main__":
    sys.exit(main())
