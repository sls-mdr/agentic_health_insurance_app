"""Download the public law and BMG pages once and store them as Markdown + meta.yaml.

Leaflets (doc_type "leaflet") are hand-written and never fetched.
Usage: uv run python scripts/fetch_knowledge.py [--force]
"""

import argparse
import html
import re
import sys
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]
KNOWLEDGE = ROOT / "knowledge"


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


class _LawParser(HTMLParser):
    """Collects § number, title and the text of each div.jurAbsatz."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.number = self.title = ""
        self.absaetze: list[str] = []
        self._field: str | None = None
        self._absatz_depth = 0
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if self._absatz_depth:
            if tag == "div":
                self._absatz_depth += 1
            if tag in ("dt", "dd", "br", "p"):
                self._buf.append(" ")
            return
        if tag == "span" and cls == "jnenbez":
            self._field = "number"
        elif tag == "span" and cls == "jnentitel":
            self._field = "title"
        elif tag == "div" and cls == "jurAbsatz":
            self._absatz_depth, self._buf = 1, []

    def handle_endtag(self, tag):
        if self._absatz_depth and tag == "div":
            self._absatz_depth -= 1
            if not self._absatz_depth:
                text = _clean("".join(self._buf))
                if text:
                    self.absaetze.append(text)
        elif tag == "span":
            self._field = None

    def handle_data(self, data):
        if self._absatz_depth:
            self._buf.append(data)
        elif self._field == "number" and not self.number:
            self.number = _clean(data)
        elif self._field == "title" and not self.title:
            self.title = _clean(data)


def html_to_law_markdown(page: str, law_label: str, title_hint: str = "") -> str:
    """`## § <n> <title> (<LAW>)` followed by one line per Absatz.

    `title_hint` is used when the law has no official heading (e.g. SGG).
    """
    p = _LawParser()
    p.feed(page)
    heading = f"## {p.number} {p.title or title_hint} ({law_label})".replace("  ", " ")
    return heading + "\n" + "".join(a + "\n" for a in p.absaetze)


class _InfoParser(HTMLParser):
    """Headings, paragraphs and list items from the page's <main> element."""

    BLOCKS = {"h1": "# ", "h2": "## ", "h3": "### ", "h4": "### ", "p": "", "li": "- "}
    SKIP = ("nav", "script", "style", "footer", "aside", "form", "button", "figure",
            "figcaption")
    # image credits and captions are not knowledge
    NOISE = re.compile(r"^(©|copyright\b)|bildquelle|getty ?images|stock\.adobe", re.IGNORECASE)

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._in_main = 0
        self._skip = 0
        self._block: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self._in_main += 1
        if not self._in_main:
            return
        if tag in self.SKIP:
            self._skip += 1
        if tag in self.BLOCKS and not self._skip:
            self._block, self._buf = tag, []

    def handle_endtag(self, tag):
        if tag == "main":
            self._in_main = max(0, self._in_main - 1)
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == self._block:
            text = _clean("".join(self._buf))
            if text and len(text) > 2 and not self.NOISE.search(text):
                self.lines.append(self.BLOCKS[tag] + text)
            self._block = None

    def handle_data(self, data):
        if self._block and not self._skip:
            self._buf.append(data)


def html_to_info_markdown(page: str, title: str) -> str:
    p = _InfoParser()
    p.feed(page)
    lines = [ln for i, ln in enumerate(p.lines) if ln not in p.lines[:i]]  # drop repeats
    return f"# {title}\n\n" + "\n\n".join(lines) + "\n"


def _decode(response: httpx.Response) -> str:
    charset = response.charset_encoding or (
        "iso-8859-1" if "gesetze-im-internet" in str(response.url) else "utf-8")
    return response.content.decode(charset, errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="re-download existing files")
    args = parser.parse_args()
    sources = yaml.safe_load((KNOWLEDGE / "sources.yaml").read_text())
    with httpx.Client(timeout=30, follow_redirects=True,
                      headers={"User-Agent": "kk-app-knowledge-fetch/1.0"}) as client:
        for s in sources:
            if s["doc_type"] == "leaflet":
                continue
            target = KNOWLEDGE / s["collection"] / f"{s['source']}.md"
            if target.exists() and not args.force:
                continue
            r = client.get(s["url"])
            r.raise_for_status()
            page = _decode(r)
            md = (html_to_law_markdown(page, s["law"], s.get("title_hint", ""))
                  if s["doc_type"] == "law"
                  else html_to_info_markdown(page, s["title"]))
            target.write_text(md, encoding="utf-8")
            title = md.splitlines()[0].lstrip("# ").strip() if s["doc_type"] == "law" \
                else s["title"]
            meta = {"url": s["url"], "title": title, "as_of": date.today().isoformat(),
                    "doc_type": s["doc_type"]}
            target.with_suffix(".meta.yaml").write_text(
                yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8")
            print(f"fetched {s['source']}: {len(md)} chars")
    return 0


if __name__ == "__main__":
    sys.exit(main())
