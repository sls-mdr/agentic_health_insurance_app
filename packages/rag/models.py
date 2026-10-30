"""RAG result models shared with the API contract (pipeline arrives in M2)."""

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
