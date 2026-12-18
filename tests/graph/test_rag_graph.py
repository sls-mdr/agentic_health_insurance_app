import pytest
from langchain_core.messages import AIMessage

from domain import UseCase
from domain.texts import t
from model_gateway import ModelRole
from model_gateway.policy import PolicyViolation
from rag.graph import ContextGrade, QueryVariants, RagRequest, StandaloneQuestion

pytestmark = pytest.mark.graph


def simple_legal_request(**kw) -> RagRequest:
    return RagRequest(question="Frist?", history=[], collection="legal_knowledge",
                      use_case=UseCase.NOTICE_OBJECTION, **kw)


async def test_followup_is_contextualized_and_translated(rag_env):
    rag_env.script(ModelRole.PRIVATE_DATA, [
        StandaloneQuestion(question="Wie lange ist die Widerspruchsfrist?"),
        QueryVariants(variants=["Widerspruchsfrist Bescheid", "Frist Widerspruch Krankenkasse",
                                "§ 84 SGG Monat"], step_back="Rechtsbehelfe gegen Bescheide"),
        ContextGrade(sufficient=True, reason="ok"),
        AIMessage("Die Frist beträgt einen Monat [1].")])
    res = await rag_env.run(RagRequest(
        question="Und wie lange habe ich dafür Zeit?",
        history=[("user", "Ich habe einen Bescheid")],
        collection="legal_knowledge", use_case=UseCase.NOTICE_OBJECTION))
    assert res.status == "answered" and res.trace.standalone_question.startswith("Wie lange")
    assert len(res.trace.variants) == 3 and res.trace.step_back
    assert res.sources[0].number == 1
    assert rag_env.store.queries_count == 5
    assert res.answer == "Die Frist beträgt einen Monat [1]."


async def test_no_translation_variant(rag_env):
    rag_env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=True, reason="ok"),
                                            AIMessage("A [1].")])
    res = await rag_env.run(simple_legal_request(use_translation=False))
    assert res.trace.variants == ["Frist?"] and rag_env.store.queries_count == 1
    assert res.trace.step_back is None


async def test_low_scores_are_insufficient_without_model(rag_env_low_scores):
    res = await rag_env_low_scores.run(RagRequest(
        question="Wie wird das Wetter?", history=[], collection="care_knowledge",
        use_case=UseCase.CARE_GUIDANCE, use_translation=False))
    assert res.status == "insufficient" and res.answer == t("rag.insufficient")
    assert rag_env_low_scores.grade_calls == 0 and res.sources == []


async def test_grade_insufficient_stops_before_answer(rag_env):
    rag_env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=False, reason="passt nicht")])
    res = await rag_env.run(simple_legal_request(use_translation=False))
    assert res.status == "insufficient" and res.trace.grade_reason == "passt nicht"


async def test_invalid_citation_removed(rag_env):
    rag_env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=True, reason="ok"),
                                            AIMessage("A [1] B [9].")])
    res = await rag_env.run(simple_legal_request(use_translation=False))
    assert "[9]" not in res.answer and "[1]" in res.answer


async def test_care_uses_cloud_roles(rag_env):
    rag_env.script(ModelRole.CLOUD_STANDARD, [ContextGrade(sufficient=True, reason="ok")])
    rag_env.script(ModelRole.CLOUD_REASONING, [AIMessage("Pflegeberatung steht Ihnen zu [1].")])
    await rag_env.run(RagRequest(question="Pflegeberatung?", history=[],
                                 collection="care_knowledge", use_case=UseCase.CARE_GUIDANCE,
                                 use_translation=False))
    assert rag_env.calls_by_role() == {ModelRole.CLOUD_STANDARD: 1, ModelRole.CLOUD_REASONING: 1}


async def test_care_forbidden_extra_facts_rejected(rag_env):
    with pytest.raises(PolicyViolation):
        await rag_env.run(RagRequest(question="x", history=[], collection="care_knowledge",
                                     use_case=UseCase.CARE_GUIDANCE,
                                     extra_facts={"insurance_number": "A123456789"}))


async def test_sources_and_extra_facts_are_delimited(rag_env):
    rag_env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=True, reason="ok"),
                                            AIMessage("A [1].")])
    await rag_env.run(simple_legal_request(use_translation=False,
                                           extra_facts={"deadline": "2026-11-16"}))
    sent = rag_env.env.fakes[ModelRole.PRIVATE_DATA].calls[-1]
    text = "\n".join(str(m.content) for m in sent)
    assert '<source n="1"' in text and "2026-11-16" in text


async def test_events_emitted_in_order(rag_env):
    rag_env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=True, reason="ok"),
                                            AIMessage("A [1].")])
    await rag_env.run(simple_legal_request(use_translation=False))
    assert rag_env.event_types() == ["rag.query.rewritten", "rag.retrieval.completed",
                                     "rag.context.graded", "rag.answer.created"]


async def test_result_carries_full_context_texts(rag_env):
    rag_env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=True, reason="ok"),
                                            AIMessage("A [1].")])
    res = await rag_env.run(simple_legal_request(use_translation=False))
    assert res.contexts and len(res.contexts) == len(res.trace.fused)


async def test_queries_run_concurrently_and_keep_their_order(graph_env):
    """Five queries of 0.2 s each take about 0.2 s, not 1 s (feedback: run variants in
    parallel). The trace still lists them in query order."""
    import asyncio
    import time

    from tests.fakes import FakeKnowledgeStore
    from tests.graph.conftest import RagEnv

    class SlowStore(FakeKnowledgeStore):
        async def query(self, name, text, k, where=None):
            await asyncio.sleep(0.2)
            return await super().query(name, text, k, where)

    env = RagEnv(graph_env, SlowStore())
    variants = ["Widerspruchsfrist", "Frist Bescheid", "§ 84 SGG"]
    env.script(ModelRole.PRIVATE_DATA, [
        QueryVariants(variants=variants, step_back="Rechtsbehelfe"),
        ContextGrade(sufficient=True, reason="ok"), AIMessage("A [1].")])
    start = time.perf_counter()
    res = await env.run(simple_legal_request())
    elapsed = time.perf_counter() - start
    assert env.store.queries_count == 5
    assert elapsed < 0.6, f"retrieval looks sequential: {elapsed:.2f} s"
    assert list(res.trace.hits_per_query) == ["Frist?", *variants, "Rechtsbehelfe"]


class HybridStore:
    """Vector search misses § 86; the keyword list finds it."""

    def __init__(self):
        from tests.fakes import FakeKnowledgeStore, make_hit

        self._vector = FakeKnowledgeStore()
        self.keyword_hit = make_hit("legal_knowledge:sgg86:000", 0.41, section="§ 86 SGG",
                                    title="§ 86 Neuer Verwaltungsakt (SGG)")
        self.hybrid_calls = 0

    async def hybrid_query(self, name, text, k, where=None):
        self.hybrid_calls += 1
        return await self._vector.query(name, text, k, where), [self.keyword_hit]


async def test_hybrid_adds_a_keyword_list_per_query(graph_env):
    from tests.graph.conftest import RagEnv

    store = HybridStore()
    env = RagEnv(graph_env, store)
    env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=True, reason="ok"),
                                        AIMessage("A [1].")])
    res = await env.run(RagRequest(question="§ 86 SGG", history=[], collection="legal_knowledge",
                                   use_case=UseCase.NOTICE_OBJECTION, use_translation=False))
    assert list(res.trace.hits_per_query) == ["§ 86 SGG", "§ 86 SGG · Stichwortsuche"]
    assert "§ 86 SGG" in [h.section for h in res.trace.fused]
    assert store.hybrid_calls == 1
    event = graph_env.event("rag.retrieval.completed")
    assert event.payload["queries"] == 1 and event.payload["keyword_lists"] == 1


async def test_hybrid_can_be_switched_off(graph_env):
    from tests.fakes import FakeKnowledgeStore
    from tests.graph.conftest import RagEnv

    class Both(HybridStore):
        async def query(self, name, text, k, where=None):
            return await FakeKnowledgeStore().query(name, text, k, where)

    graph_env.deps.settings = graph_env.settings.model_copy(update={"rag_hybrid": False})
    store = Both()
    env = RagEnv(graph_env, store)
    env.script(ModelRole.PRIVATE_DATA, [ContextGrade(sufficient=True, reason="ok"),
                                        AIMessage("A [1].")])
    res = await env.run(simple_legal_request(use_translation=False))
    assert list(res.trace.hits_per_query) == ["Frist?"] and store.hybrid_calls == 0
