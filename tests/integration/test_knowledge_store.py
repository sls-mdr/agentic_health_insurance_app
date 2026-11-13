import pytest

pytestmark = pytest.mark.integration


@pytest.fixture
def store(settings):
    import chromadb

    from model_gateway.embeddings import make_embeddings
    from rag.store import KnowledgeStore

    client = chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)
    return KnowledgeStore(client, make_embeddings(settings))


async def test_query_with_metadata_filter(store):
    hits = await store.query("legal_knowledge", "Wie lange ist die Widerspruchsfrist?", 5,
                             where={"doc_type": "law"})
    assert hits and all(h.metadata.doc_type == "law" for h in hits)
    assert 0 <= hits[0].score <= 1
    assert any("§ 84" in h.metadata.section for h in hits)


def test_ingest_is_idempotent(store, settings):
    from pathlib import Path

    from infra.seed.ingest_knowledge import ingest_collection

    root = Path(__file__).resolve().parents[2] / "knowledge"
    stats = ingest_collection(store, root / "care_knowledge", settings.embedding_model)
    assert stats["upserted"] == 0 and stats["deleted"] == 0 and stats["unchanged"] > 100
