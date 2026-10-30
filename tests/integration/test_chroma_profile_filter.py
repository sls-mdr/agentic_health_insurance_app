import pytest

pytestmark = pytest.mark.integration


async def test_chroma_filter_by_metadata(settings):
    """Metadata filters work in Chroma. Person-scoped collections (profile_context) arrive
    in Phase 2; this checks the filter mechanism they will rely on."""
    import chromadb

    from model_gateway.embeddings import make_embeddings
    from rag.store import KnowledgeStore

    store = KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                               port=settings.chroma_port),
                           make_embeddings(settings))
    hits = await store.query("care_knowledge", "Pflegegeld Pflegegrad", 8,
                             where={"doc_type": "law"})
    assert hits and all(h.metadata.doc_type == "law" for h in hits)
    leaflets = await store.query("care_knowledge", "Pflegegeld Pflegegrad", 8,
                                 where={"doc_type": "leaflet"})
    assert leaflets and all(h.metadata.doc_type == "leaflet" for h in leaflets)


def test_ingest_is_idempotent(settings):
    from pathlib import Path

    import chromadb

    from infra.seed.ingest_knowledge import COLLECTIONS, ingest_collection
    from model_gateway.embeddings import make_embeddings
    from rag.store import KnowledgeStore

    store = KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                               port=settings.chroma_port),
                           make_embeddings(settings))
    root = Path(__file__).resolve().parents[2] / "knowledge"
    for _ in range(2):
        stats = [ingest_collection(store, root / c, settings.embedding_model)
                 for c in COLLECTIONS]
    assert all(s["upserted"] == 0 and s["deleted"] == 0 for s in stats)
