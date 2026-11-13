"""ChromaDB knowledge store with cosine distance and an idempotent ingest plan."""

import asyncio
from dataclasses import dataclass, field

from langchain_core.embeddings import Embeddings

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

        def run():
            return self._collection(name).query(query_embeddings=[vector], n_results=k,
                                                where=where or None,
                                                include=["documents", "metadatas", "distances"])

        res = await asyncio.to_thread(run)
        hits = []
        for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0],
                                        res["metadatas"][0], res["distances"][0]):
            hits.append(Hit(chunk_id=cid, text=doc, metadata=ChunkMetadata(**meta),
                            score=max(0.0, min(1.0, 1.0 - float(dist)))))
        return hits
