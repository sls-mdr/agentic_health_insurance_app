"""The tuning report replays fusion offline; it must match the production function."""

import random

import pytest

from rag.fusion import reciprocal_rank_fusion
from scripts.rag_tuning_report import fuse, is_relevant
from tests.fakes import make_hit

pytestmark = pytest.mark.unit


def test_offline_fusion_matches_production():
    rnd = random.Random(7)
    ranked = []
    for _ in range(5):
        ids = rnd.sample(range(20), 10)
        ranked.append([make_hit(f"c:doc{i}:000", round(rnd.uniform(0.3, 0.9), 4)) for i in ids])
    as_dicts = [[{"chunk_id": h.chunk_id, "score": h.score} for h in hits] for hits in ranked]
    for k, final_k, rrf_k in [(5, 6, 60), (3, 4, 1), (10, 8, 10)]:
        expected = reciprocal_rank_fusion([hits[:k] for hits in ranked], k=rrf_k, top_n=final_k)
        got = fuse(as_dicts, k, final_k, rrf_k)
        assert [h["chunk_id"] for h in got] == [h.chunk_id for h in expected]


def test_relevance_proxy():
    ref = ["Der Widerspruch ist binnen eines Monats nach Bekanntgabe einzulegen."]
    assert is_relevant("Widerspruch binnen eines Monats nach Bekanntgabe", ref)
    assert not is_relevant("Pflegegeld für selbst beschaffte Pflegehilfen", ref)
