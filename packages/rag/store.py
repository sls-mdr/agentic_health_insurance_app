"""ChromaDB knowledge store with cosine distance and an idempotent ingest plan."""

import asyncio
import hashlib
import math
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from langchain_core.embeddings import Embeddings

from rag.keyword import BM25Index, KeywordDoc
from rag.models import Chunk, ChunkMetadata, Hit

BATCH = 64
KEYWORD_REFRESH_S = 60.0  # how often the BM25 index checks Chroma for a re-ingest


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
    def __init__(self, client, embeddings: Embeddings,
                 keyword_refresh_s: float = KEYWORD_REFRESH_S,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._client = client
        self._embeddings = embeddings
        self._keyword: dict[str, tuple[BM25Index, str, float]] = {}  # index, fingerprint, checked
        self._keyword_lock = threading.Lock()
        self._keyword_refresh_s = keyword_refresh_s
        self._clock = clock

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

    @staticmethod
    def _fingerprint(ids: list[str], metadatas: list) -> str:
        """Changes whenever a chunk is added, removed or re-embedded with new text."""
        pairs = sorted(f"{cid}={(m or {}).get('content_hash', '')}"
                       for cid, m in zip(ids, metadatas or []))
        return hashlib.sha256("\n".join(pairs).encode()).hexdigest()

    def _keyword_index(self, name: str) -> BM25Index:
        """Built from the documents in Chroma on first use.

        At most every `keyword_refresh_s` seconds the chunk ids and content hashes are read
        again (metadata only, cheap); after a re-ingest the index is rebuilt, so the keyword
        search never serves old texts and the API needs no restart.
        """
        with self._keyword_lock:
            now = self._clock()
            cached = self._keyword.get(name)
            if cached and now - cached[2] < self._keyword_refresh_s:
                return cached[0]
            col = self._collection(name)
            if cached:
                meta = col.get(include=["metadatas"])
                fingerprint = self._fingerprint(meta["ids"], meta["metadatas"])
                if fingerprint == cached[1]:
                    self._keyword[name] = (cached[0], fingerprint, now)
                    return cached[0]
            got = col.get(include=["documents", "metadatas"])
            docs = [KeywordDoc(cid, f"{(meta or {}).get('section', '')}\n{doc}", meta or {})
                    for cid, doc, meta in zip(got["ids"], got["documents"] or [],
                                              got["metadatas"] or [])]
            index = BM25Index(docs)
            self._keyword[name] = (index, self._fingerprint(got["ids"], got["metadatas"]), now)
            return index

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
