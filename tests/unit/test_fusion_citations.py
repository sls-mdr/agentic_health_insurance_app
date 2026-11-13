import pytest

from rag.citations import select_displayed_sources, validate_citations
from rag.fusion import reciprocal_rank_fusion
from rag.models import ChunkMetadata, Hit, Source

pytestmark = pytest.mark.unit


def hit(cid: str, score: float) -> Hit:
    return Hit(chunk_id=cid, text=cid, score=score, metadata=ChunkMetadata(
        chunk_id=cid, collection="c", source="s", url="u", title="t", section="s", as_of="d",
        doc_type="law", embedding_model="m", content_hash="h"))


def src(n: int) -> Source:
    return Source(number=n, title=f"T{n}", url="u", excerpt="e", score=0.5, as_of="d",
                  collection="c", section="s")


def test_rrf_merges_and_ranks():
    a, b, c = hit("a", .9), hit("b", .8), hit("c", .7)
    fused = reciprocal_rank_fusion([[a, b], [b, c], [b, a]], top_n=3)
    assert [h.chunk_id for h in fused] == ["b", "a", "c"]


def test_rrf_dedupes_and_keeps_best_cosine():
    assert len(reciprocal_rank_fusion([[hit("a", .9)], [hit("a", .5)]])) == 1
    assert reciprocal_rank_fusion([[hit("a", .5)], [hit("a", .9)]])[0].score == .9


def test_rrf_top_n():
    assert len(reciprocal_rank_fusion([[hit(str(i), .5) for i in range(10)]], top_n=6)) == 6


def test_unknown_citation_removed():
    r = validate_citations("Die Frist ist ein Monat [1]. Siehe auch [7].", [src(1), src(2)])
    assert r.answer == "Die Frist ist ein Monat [1]. Siehe auch." and r.removed == [7]
    assert r.cited == [1]


def test_multi_marker():
    assert validate_citations("Text [1, 2].", [src(1), src(2)]).cited == [1, 2]


def test_multi_marker_partially_unknown():
    r = validate_citations("Text [1, 9].", [src(1)])
    assert r.answer == "Text [1]." and r.removed == [9]


def test_select_displayed_sources():
    sources = [src(1), src(2), src(3)]
    assert [s.number for s in select_displayed_sources(sources, [2])] == [2]
    assert len(select_displayed_sources(sources, [])) == 3
