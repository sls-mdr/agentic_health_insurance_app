"""RAG result models shared with the API contract (pipeline arrives in M2)."""

from typing import Literal

from pydantic import BaseModel


class Source(BaseModel):
    number: int
    title: str
    url: str
    excerpt: str
    score: float
    as_of: str
    collection: str
    section: str


class HitView(BaseModel):
    number: int | None
    title: str
    section: str
    score: float


class RagTrace(BaseModel):
    original_question: str
    standalone_question: str
    variants: list[str]
    step_back: str | None
    hits_per_query: dict[str, list[HitView]]
    fused: list[HitView]
    grade_sufficient: bool
    grade_reason: str


class ChunkMetadata(BaseModel):
    chunk_id: str
    collection: str
    source: str
    url: str
    title: str
    section: str
    as_of: str
    lang: str = "de"
    doc_type: Literal["law", "info", "leaflet"]
    embedding_model: str
    content_hash: str


class Chunk(BaseModel):
    id: str
    text: str
    metadata: ChunkMetadata


class Hit(BaseModel):
    chunk_id: str
    text: str
    metadata: ChunkMetadata
    score: float  # 1 - cosine distance
