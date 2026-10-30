"""Idempotent knowledge ingest: load → chunk → plan → apply, per collection.

Unchanged chunks (same content hash and embedding model) are skipped, so a second
run costs nothing. Logs the OpenRouter credit used by this run.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402

from app_settings import Settings, get_settings  # noqa: E402
from rag.chunking import chunk_document, load_documents  # noqa: E402
from rag.store import KnowledgeStore, plan_ingest  # noqa: E402

COLLECTIONS = ("legal_knowledge", "care_knowledge")


def ingest_collection(store: KnowledgeStore, collection_dir: Path,
                      embedding_model: str) -> dict[str, int]:
    name = collection_dir.name
    store.ensure_collection(name)
    chunks = [c for d in load_documents(collection_dir) for c in chunk_document(d,
                                                                               embedding_model)]
    plan = plan_ingest(chunks, store.existing(name))
    store.upsert(name, plan.upsert)
    store.delete(name, plan.delete)
    return {"upserted": len(plan.upsert), "deleted": len(plan.delete),
            "unchanged": plan.unchanged}


def credit_used(settings: Settings) -> float | None:
    try:
        r = httpx.get(f"{settings.openrouter_base_url}/key", timeout=10, headers={
            "Authorization": f"Bearer {settings.openrouter_api_key.get_secret_value()}"})
        return float(r.json()["data"]["usage"])
    except (httpx.HTTPError, KeyError, ValueError, TypeError):
        return None


def main() -> None:
    import chromadb

    from model_gateway.embeddings import make_embeddings

    settings = get_settings()
    store = KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                               port=settings.chroma_port),
                           make_embeddings(settings))
    before = credit_used(settings)
    for name in COLLECTIONS:
        stats = ingest_collection(store, ROOT / "knowledge" / name, settings.embedding_model)
        print(f"ingest {name}: {stats}")
    after = credit_used(settings)
    if before is not None and after is not None:
        print(f"ingest credit used: {after - before:.6f} USD")


if __name__ == "__main__":
    main()
