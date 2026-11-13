import pytest

from rag.models import Chunk, ChunkMetadata
from rag.store import plan_ingest

pytestmark = pytest.mark.unit


def chunk(cid: str, content_hash: str, model: str = "m") -> Chunk:
    return Chunk(id=cid, text="t", metadata=ChunkMetadata(
        chunk_id=cid, collection="c", source="s", url="u", title="t", section="s",
        as_of="d", doc_type="law", embedding_model=model, content_hash=content_hash))


def test_plan_skips_unchanged_and_deletes_removed():
    a, b = chunk("a", "h1"), chunk("b", "h2")
    plan = plan_ingest([a, b], {"a": ("h1", "m"), "b": ("old", "m"), "gone": ("h", "m")})
    assert [c.id for c in plan.upsert] == ["b"] and plan.delete == ["gone"]
    assert plan.unchanged == 1


def test_model_change_reingests_all():
    assert len(plan_ingest([chunk("a", "h1")], {"a": ("h1", "other-model")}).upsert) == 1
