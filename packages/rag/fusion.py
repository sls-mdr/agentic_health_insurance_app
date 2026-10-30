from rag.models import Hit


def reciprocal_rank_fusion(ranked: list[list[Hit]], k: int = 60, top_n: int = 6) -> list[Hit]:
    """Σ 1/(k + rank) per chunk (rank from 1). Duplicates merge; each fused hit keeps its
    best cosine score for display. Ties break on that score."""
    rrf: dict[str, float] = {}
    best: dict[str, Hit] = {}
    for hits in ranked:
        for rank, h in enumerate(hits, start=1):
            rrf[h.chunk_id] = rrf.get(h.chunk_id, 0.0) + 1.0 / (k + rank)
            if h.chunk_id not in best or h.score > best[h.chunk_id].score:
                best[h.chunk_id] = h
    order = sorted(rrf, key=lambda cid: (rrf[cid], best[cid].score), reverse=True)
    return [best[cid] for cid in order[:top_n]]
