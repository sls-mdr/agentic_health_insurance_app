"""Chunking (Spec 5.6): one chunk per Absatz for laws, recursive splitting for prose.

Law file format (written by scripts/fetch_knowledge.py):
- line 1: `## § <n> <title> (<law>)`
- a line starting with `(<n>)` starts a new Absatz
- a line starting with `(+++` is a hint (e.g. updated amounts) and becomes its own chunk
- any other line continues the previous Absatz (e.g. a list item)
No line may be lost: chunk_legal raises ValueError if one is.
"""

import hashlib
import re
from pathlib import Path
from typing import Literal

import yaml
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel

from rag.models import Chunk, ChunkMetadata

_LAW_HEADING = re.compile(r"^##\s*§\s*(?P<num>\S+)\s.*\((?P<law>[^)]+)\)\s*$")
_ABSATZ = re.compile(r"^\((?P<n>\d+[a-z]?)\)\s")
_HINT = re.compile(r"^\(\+\+\+")
_TOP_ITEM = re.compile(r"^  (?P<nr>\d+[a-z]?|[a-z]{1,2})[.)]\s")  # first list level only
LIST_SPLIT_MIN_CHARS = 1500  # longer Absätze with a list are split per number
_MD_HEADING = re.compile(r"^#{1,6}\s+(?P<title>.+?)\s*$", re.MULTILINE)

_SPLITTER = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100,
                                           add_start_index=True)


class KnowledgeDoc(BaseModel):
    collection: str
    source: str
    path: Path
    url: str
    title: str
    as_of: str
    doc_type: Literal["law", "info", "leaflet"]
    lang: str = "de"
    text: str


def load_documents(collection_dir: Path) -> list[KnowledgeDoc]:
    docs = []
    for md in sorted(collection_dir.glob("*.md")):
        meta = yaml.safe_load(md.with_suffix(".meta.yaml").read_text(encoding="utf-8"))
        docs.append(KnowledgeDoc(collection=collection_dir.name, source=md.stem, path=md,
                                 url=meta["url"], title=meta["title"], as_of=str(meta["as_of"]),
                                 doc_type=meta["doc_type"],
                                 text=md.read_text(encoding="utf-8")))
    return docs


def _chunk(doc: KnowledgeDoc, index: int, text: str, section: str, model: str) -> Chunk:
    chunk_id = f"{doc.collection}:{doc.source}:{index:03d}"
    return Chunk(id=chunk_id, text=text, metadata=ChunkMetadata(
        chunk_id=chunk_id, collection=doc.collection, source=doc.source, url=doc.url,
        title=doc.title, section=section, as_of=doc.as_of, lang=doc.lang,
        doc_type=doc.doc_type, embedding_model=model,
        content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest()))


def _group_law_lines(body: list[str]) -> list[tuple[str, list[str]]]:
    """Groups body lines into ("pre" | "absatz" | "hint", lines) in document order."""
    groups: list[tuple[str, list[str]]] = []
    for line in body:
        kind = ("hint" if _HINT.match(line) else
                "absatz" if _ABSATZ.match(line) else None)  # indented lines never start one
        if kind == "hint" and groups and groups[-1][0] == "hint":
            groups[-1][1].append(line)
        elif kind is not None:
            groups.append((kind, [line]))
        elif groups:
            groups[-1][1].append(line)  # continuation of the running group
        else:
            groups.append(("pre", [line]))
    return groups


def assert_complete(source: str, body: list[str], chunks: list[Chunk]) -> None:
    """Every non-empty body line must appear as a whole line in at least one chunk."""
    seen = {ln.strip() for c in chunks for ln in c.text.splitlines()}
    for line in body:
        if line.strip() and line.strip() not in seen:
            raise ValueError(f"{source}: Zeile fehlt im Chunking: {line.strip()[:80]}")


def _split_absatz(lines: list[str]) -> list[tuple[str | None, list[str]]]:
    """Long Absatz with a list → (label, lead lines + item lines) per top-level item.

    Unindented text between two lists becomes the lead of the next list ("Liste 2 Nr. 1");
    unindented text after the last list becomes its own part (label None).
    """
    starts = [i for i, ln in enumerate(lines) if _TOP_ITEM.match(ln)]
    if len("\n".join(lines)) <= LIST_SPLIT_MIN_CHARS or len(starts) < 2:
        return [(None, lines)]
    parts: list[tuple[str | None, list[str]]] = []
    lead, list_no, i = lines[:starts[0]], 1, starts[0]
    while i < len(lines):
        item = _TOP_ITEM.match(lines[i])
        if item:
            j = i + 1
            while j < len(lines) and lines[j].startswith(" ") and not _TOP_ITEM.match(lines[j]):
                j += 1
            prefix = f"Liste {list_no} " if list_no > 1 else ""
            parts.append((f"{prefix}Nr. {item['nr']}", lead + lines[i:j]))
        elif lines[i].startswith(" "):  # deeper line after unindented text: keep with it
            j = i + 1
            parts[-1][1].append(lines[i])
        else:
            j = i
            while j < len(lines) and not lines[j].startswith(" "):
                j += 1
            if j < len(lines) and _TOP_ITEM.match(lines[j]):
                lead, list_no = lines[i:j], list_no + 1  # a new list follows
            else:
                parts.append((None, lines[i:j]))
        i = j
    return parts


def chunk_legal(doc: KnowledgeDoc, model: str) -> list[Chunk]:
    lines = [ln.rstrip() for ln in doc.text.strip().splitlines() if ln.strip()]
    heading, body = lines[0].strip(), lines[1:]
    m = _LAW_HEADING.match(heading)
    num, law = (m["num"], m["law"]) if m else ("?", doc.title)
    groups = _group_law_lines(body)
    if not any(kind == "absatz" for kind, _ in groups):
        chunks = [_chunk(doc, 0, "\n".join([heading, *body]), f"§ {num} {law}", model)]
    else:
        chunks = []
        for kind, group in groups:
            if kind == "absatz":
                absatz = _ABSATZ.match(group[0])["n"]  # type: ignore[index]
                for label, part in _split_absatz(group):
                    section = f"§ {num} Abs. {absatz}" + (f" {label}" if label else "") + f" {law}"
                    chunks.append(_chunk(doc, len(chunks), "\n".join([heading, *part]), section,
                                         model))
                continue
            if kind == "hint":
                section = f"§ {num} Hinweis {law}"
            else:
                section = f"§ {num} {law}"
            chunks.append(_chunk(doc, len(chunks), "\n".join([heading, *group]), section, model))
    assert_complete(doc.source, body, chunks)
    return chunks


def chunk_prose(doc: KnowledgeDoc, model: str) -> list[Chunk]:
    headings = [(m.start(), m["title"]) for m in _MD_HEADING.finditer(doc.text)]
    chunks = []
    for i, piece in enumerate(_SPLITTER.create_documents([doc.text])):
        start = piece.metadata.get("start_index", 0)
        # nearest heading at or before the chunk's start, else the document title
        before = [title for pos, title in headings if pos <= start]
        section = before[-1] if before else doc.title
        chunks.append(_chunk(doc, i, piece.page_content, section, model))
    return chunks


def chunk_document(doc: KnowledgeDoc, embedding_model: str) -> list[Chunk]:
    if doc.doc_type == "law":
        return chunk_legal(doc, embedding_model)
    return chunk_prose(doc, embedding_model)
