"""Exact §-references: vector search alone vs. hybrid search (vector + BM25, fused by RRF).

Needs Chroma with the knowledge base (make up-light) and the key for query embeddings.

    uv run python scripts/hybrid_search_check.py

Prints the rank of the expected paragraph among the 6 fused sources (no query translation,
k = 5, as in the RAG graph). Results: docs/hybrid_search.md.
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

REFERENCES = [  # (collection, query, expected section prefix)
    ("legal_knowledge", "§ 84 SGG", "§ 84 "),
    ("legal_knowledge", "Was steht in § 84 SGG?", "§ 84 "),
    ("legal_knowledge", "§ 66 SGG", "§ 66 "),
    ("legal_knowledge", "§ 86 SGG", "§ 86"),
    ("legal_knowledge", "§ 78 SGG Vorverfahren", "§ 78 "),
    ("legal_knowledge", "§ 85 Abs. 2 SGG", "§ 85 Abs. 2"),
    ("legal_knowledge", "§ 37 SGB X", "§ 37 "),
    ("legal_knowledge", "§ 13 Abs. 3 SGB V", "§ 13 Abs. 3"),
    ("legal_knowledge", "§ 33 SGB V Hilfsmittel", "§ 33 "),
    ("legal_knowledge", "Paragraf 62 SGG", "§ 62 "),
    ("care_knowledge", "§ 7a SGB XI", "§ 7a "),
    ("care_knowledge", "§ 37 SGB XI", "§ 37 "),
    ("care_knowledge", "§ 45b SGB XI Entlastungsbetrag", "§ 45b"),
    ("care_knowledge", "§ 39 SGB XI", "§ 39 "),
    ("care_knowledge", "§ 15 Abs. 3 SGB XI", "§ 15 Abs. 3"),
    ("care_knowledge", "§ 18 SGB XI", "§ 18 "),
]


async def main() -> None:
    import chromadb

    from app_settings import get_settings
    from model_gateway.embeddings import make_embeddings
    from rag.fusion import reciprocal_rank_fusion
    from rag.store import KnowledgeStore

    settings = get_settings()
    store = KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                               port=settings.chroma_port),
                           make_embeddings(settings))

    def rank(hits, prefix):
        return next((i for i, h in enumerate(hits, 1)
                     if h.metadata.section.startswith(prefix)), None)

    print("| Query | vector only: rank | hybrid: rank |\n|---|---|---|")
    found = {"vector": 0, "hybrid": 0}
    for collection, query, prefix in REFERENCES:
        vector, keyword = await store.hybrid_query(collection, query, 5, where={"lang": "de"})
        rv = rank(reciprocal_rank_fusion([vector], top_n=6), prefix)
        rh = rank(reciprocal_rank_fusion([vector, keyword], top_n=6), prefix)
        found["vector"] += rv is not None
        found["hybrid"] += rh is not None
        print(f"| {query} | {rv or '–'} | {rh or '–'} |")
    n = len(REFERENCES)
    print(f"\nin the 6 sources: vector {found['vector']}/{n}, hybrid {found['hybrid']}/{n}")


if __name__ == "__main__":
    asyncio.run(main())
