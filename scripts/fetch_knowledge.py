"""Download the public law and BMG pages and store them as Markdown + meta.yaml.

Leaflets (doc_type "leaflet") are hand-written and never fetched.
Usage: uv run python scripts/fetch_knowledge.py [--force] [--only-laws]
Recurring check against the live pages: scripts/check_knowledge.py (make knowledge-check).

Law list items become their own lines, indented two spaces per list level, so that
rag.chunking keeps them with their Absatz (see the format contract there).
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


_NEWLINE, _INDENT = "\x00", "\x01"  # markers inside the Absatz buffer, never in page text


def _absatz_lines(raw: str) -> str:
    """Turns a marked Absatz buffer into clean lines with list indentation."""
    lines = []
    for part in raw.split(_NEWLINE):
        depth = len(part) - len(part.lstrip(_INDENT))
        text = _clean(part.lstrip(_INDENT))
        if text:
            lines.append("  " * depth + text)
    return "\n".join(lines)


class _LawParser(HTMLParser):
    """Collects § number, title and the text of each div.jurAbsatz (lists as lines)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.number = self.title = ""
        self.absaetze: list[str] = []
        self._field: str | None = None
        self._absatz_depth = 0
        self._list_depth = 0
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        cls = dict(attrs).get("class") or ""
        if self._absatz_depth:
            if tag == "div":
                self._absatz_depth += 1
            if tag == "dl":
                self._list_depth += 1
            elif tag == "dt":
                self._buf.append(_NEWLINE + _INDENT * self._list_depth)
            elif tag in ("dd", "br", "p", "div"):
                self._buf.append(" ")
            return
        if tag == "span" and cls == "jnenbez":
            self._field = "number"
        elif tag == "span" and cls == "jnentitel":
            self._field = "title"
        elif tag == "div" and cls == "jurAbsatz":
            self._absatz_depth, self._list_depth, self._buf = 1, 0, []

    def handle_endtag(self, tag):
        if self._absatz_depth and tag == "dl":
            self._list_depth = max(0, self._list_depth - 1)
            self._buf.append(_NEWLINE + _INDENT * self._list_depth)
        elif self._absatz_depth and tag in ("dd", "p"):
            self._buf.append(" ")
        elif self._absatz_depth and tag == "div":
            self._buf.append(" ")
            self._absatz_depth -= 1
            if not self._absatz_depth:
                text = _absatz_lines("".join(self._buf))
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


def render(source: dict, page: str) -> tuple[str, str]:
    """Markdown and title of one fetched source page, as stored under knowledge/."""
    if source["doc_type"] == "law":
        md = html_to_law_markdown(page, source["law"], source.get("title_hint", ""))
        return md, md.splitlines()[0].lstrip("# ").strip()
    return html_to_info_markdown(page, source["title"]), source["title"]


def fetch(client: httpx.Client, source: dict) -> tuple[str, str]:
    r = client.get(source["url"])
    r.raise_for_status()
    return render(source, _decode(r))


def write_source(source: dict, md: str, title: str) -> Path:
    """Writes `<source>.md` and its meta.yaml; as_of is the day the text was fetched."""
    target = KNOWLEDGE / source["collection"] / f"{source['source']}.md"
    target.write_text(md, encoding="utf-8")
    meta = {"url": source["url"], "title": title, "as_of": date.today().isoformat(),
            "doc_type": source["doc_type"]}
    target.with_suffix(".meta.yaml").write_text(
        yaml.safe_dump(meta, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return target


def load_sources() -> list[dict]:
    return yaml.safe_load((KNOWLEDGE / "sources.yaml").read_text(encoding="utf-8"))


def http_client() -> httpx.Client:
    return httpx.Client(timeout=30, follow_redirects=True,
                        headers={"User-Agent": "kk-app-knowledge-fetch/1.0"})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="re-download existing files")
    parser.add_argument("--only-laws", action="store_true", help="skip BMG info pages")
    args = parser.parse_args()
    with http_client() as client:
        for s in load_sources():
            if s["doc_type"] == "leaflet" or (args.only_laws and s["doc_type"] != "law"):
                continue
            target = KNOWLEDGE / s["collection"] / f"{s['source']}.md"
            if target.exists() and not args.force:
                continue
            md, title = fetch(client, s)
            write_source(s, md, title)
            print(f"fetched {s['source']}: {len(md)} chars")
    return 0


if __name__ == "__main__":
    sys.exit(main())
