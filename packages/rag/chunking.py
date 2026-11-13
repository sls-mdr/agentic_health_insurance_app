"""Chunking (Spec 5.6): one chunk per Absatz for laws, recursive splitting for prose."""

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


def chunk_legal(doc: KnowledgeDoc, model: str) -> list[Chunk]:
    lines = [ln.strip() for ln in doc.text.strip().splitlines() if ln.strip()]
    heading, body = lines[0], lines[1:]
    m = _LAW_HEADING.match(heading)
    num, law = (m["num"], m["law"]) if m else ("?", doc.title)
    numbered = [ln for ln in body if _ABSATZ.match(ln)]
    if not numbered:
        return [_chunk(doc, 0, heading + "\n" + "\n".join(body), f"§ {num} {law}", model)]
    chunks = []
    for i, line in enumerate(numbered):
        absatz = _ABSATZ.match(line)["n"]  # type: ignore[index]
        chunks.append(_chunk(doc, i, heading + "\n" + line, f"§ {num} Abs. {absatz} {law}",
                             model))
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
