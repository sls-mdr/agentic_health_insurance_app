"""ChromaDB knowledge store with cosine distance and an idempotent ingest plan."""

import asyncio
import math
import threading
from dataclasses import dataclass, field

from langchain_core.embeddings import Embeddings

from rag.keyword import BM25Index, KeywordDoc
from rag.models import Chunk, ChunkMetadata, Hit

BATCH = 64


@dataclass
class IngestPlan:
    upsert: list[Chunk] = field(default_factory=list)
    delete: list[str] = field(default_factory=list)
    unchanged: int = 0


def plan_ingest(chunks: list[Chunk], existing: dict[str, tuple[str, str]]) -> IngestPlan:
    """A chunk is unchanged when content hash and embedding model both match."""
    plan = IngestPlan()
    wanted = set()
    for c in chunks:
        wanted.add(c.id)
        if existing.get(c.id) == (c.metadata.content_hash, c.metadata.embedding_model):
            plan.unchanged += 1
        else:
            plan.upsert.append(c)
    plan.delete = sorted(cid for cid in existing if cid not in wanted)
    return plan


class KnowledgeStore:
    def __init__(self, client, embeddings: Embeddings) -> None:
        self._client = client
        self._embeddings = embeddings
        self._keyword: dict[str, BM25Index] = {}
        self._keyword_lock = threading.Lock()

    def _collection(self, name: str):
        return self._client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})

    def ensure_collection(self, name: str) -> None:
        self._collection(name)

    def existing(self, name: str) -> dict[str, tuple[str, str]]:
        got = self._collection(name).get(include=["metadatas"])
        return {cid: (str(m.get("content_hash")), str(m.get("embedding_model")))
                for cid, m in zip(got["ids"], got["metadatas"] or [])}

    def upsert(self, name: str, chunks: list[Chunk]) -> None:
        col = self._collection(name)
        for i in range(0, len(chunks), BATCH):
            batch = chunks[i:i + BATCH]
            vectors = self._embeddings.embed_documents([c.text for c in batch])
            col.upsert(ids=[c.id for c in batch], documents=[c.text for c in batch],
                       metadatas=[c.metadata.model_dump() for c in batch], embeddings=vectors)

    def delete(self, name: str, ids: list[str]) -> None:
        if ids:
            self._collection(name).delete(ids=ids)

    async def query(self, name: str, text: str, k: int,
                    where: dict | None = None) -> list[Hit]:
        vector = await self._embeddings.aembed_query(text)
        return await asyncio.to_thread(self._vector_hits, name, vector, k, where)

    async def hybrid_query(self, name: str, text: str, k: int,
                           where: dict | None = None) -> tuple[list[Hit], list[Hit]]:
        """Vector hits and keyword (BM25) hits for one query, with one embedding call.

        Keyword hits carry their cosine score too, so the score gate and the UI treat every
        hit alike; the BM25 score only decides the keyword list's order.
        """
        vector = await self._embeddings.aembed_query(text)

        def run() -> tuple[list[Hit], list[Hit]]:
            return (self._vector_hits(name, vector, k, where),
                    self._keyword_hits(name, text, vector, k, where))

        return await asyncio.to_thread(run)

    def _vector_hits(self, name: str, vector: list[float], k: int,
                     where: dict | None) -> list[Hit]:
        res = self._collection(name).query(query_embeddings=[vector], n_results=k,
                                           where=where or None,
                                           include=["documents", "metadatas", "distances"])
        hits = []
        for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0],
                                        res["metadatas"][0], res["distances"][0]):
            hits.append(Hit(chunk_id=cid, text=doc, metadata=ChunkMetadata(**meta),
                            score=max(0.0, min(1.0, 1.0 - float(dist)))))
        return hits

    def _keyword_index(self, name: str) -> BM25Index:
        """Built on first use from the documents in Chroma. The ingest runs before the API
        starts (migration service), so the index is current; re-ingest → restart the API."""
        with self._keyword_lock:
            if name not in self._keyword:
                got = self._collection(name).get(include=["documents", "metadatas"])
                docs = [KeywordDoc(cid, f"{(meta or {}).get('section', '')}\n{doc}", meta or {})
                        for cid, doc, meta in zip(got["ids"], got["documents"] or [],
                                                  got["metadatas"] or [])]
                self._keyword[name] = BM25Index(docs)
            return self._keyword[name]

    def _keyword_hits(self, name: str, text: str, vector: list[float], k: int,
                      where: dict | None) -> list[Hit]:
        index = self._keyword_index(name)
        top = index.search(text, k, where)
        if not top:
            return []
        ids = [index.docs[i].chunk_id for i, _ in top]
        got = self._collection(name).get(ids=ids,
                                         include=["documents", "metadatas", "embeddings"])
        by_id = {cid: (doc, meta, emb) for cid, doc, meta, emb in
                 zip(got["ids"], got["documents"], got["metadatas"], got["embeddings"])}
        return [Hit(chunk_id=cid, text=by_id[cid][0], metadata=ChunkMetadata(**by_id[cid][1]),
                    score=max(0.0, min(1.0, _cosine(vector, by_id[cid][2]))))
                for cid in ids if cid in by_id]


def _cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0
