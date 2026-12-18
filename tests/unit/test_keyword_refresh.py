import pytest

from rag.store import KnowledgeStore

pytestmark = pytest.mark.unit


class FakeCollection:
    def __init__(self):
        self.chunks = {"c1": ("Widerspruch innerhalb eines Monats", "h1")}
        self.full_reads = 0

    def get(self, include):
        ids = list(self.chunks)
        out = {"ids": ids, "metadatas": [{"content_hash": self.chunks[i][1], "section": ""}
                                         for i in ids]}
        if "documents" in include:
            self.full_reads += 1
            out["documents"] = [self.chunks[i][0] for i in ids]
        return out


class FakeClient:
    def __init__(self, col):
        self.col = col

    def get_or_create_collection(self, name, metadata=None):
        return self.col


@pytest.fixture
def setup():
    col, now = FakeCollection(), [0.0]
    store = KnowledgeStore(FakeClient(col), embeddings=None, keyword_refresh_s=60,
                           clock=lambda: now[0])
    return store, col, now


def test_index_is_reused_within_the_refresh_window(setup):
    store, col, now = setup
    first = store._keyword_index("legal_knowledge")
    col.chunks["c2"] = ("Pflegegeld", "h2")
    now[0] = 30
    assert store._keyword_index("legal_knowledge") is first and col.full_reads == 1


def test_unchanged_chunks_keep_the_index_after_the_window(setup):
    store, col, now = setup
    first = store._keyword_index("legal_knowledge")
    now[0] = 61
    assert store._keyword_index("legal_knowledge") is first and col.full_reads == 1


def test_reingest_rebuilds_the_index(setup):
    store, col, now = setup
    store._keyword_index("legal_knowledge")
    col.chunks["c1"] = ("Pflegegeld beträgt 359 Euro", "h1-new")
    now[0] = 61
    index = store._keyword_index("legal_knowledge")
    assert col.full_reads == 2
    assert [index.docs[i].chunk_id for i, _ in index.search("Pflegegeld", 5)] == ["c1"]
