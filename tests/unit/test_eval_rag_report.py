import pytest

from scripts.eval_rag import EvalSummary, render_report

pytestmark = pytest.mark.unit


def test_report_table():
    md = render_report([EvalSummary(collection="legal_knowledge", variant="with_qt", n=10,
                                    faithfulness=.81, answer_relevancy=.77,
                                    context_precision=.7, context_recall=.66, cost_usd=0.12)])
    assert "| legal_knowledge | with_qt | 10 | 0.81 | 0.77 | 0.70 | 0.66 |" in md


def test_report_handles_missing_cost_and_sorts():
    rows = [EvalSummary(collection="legal_knowledge", variant="without_qt", n=5, faithfulness=.5,
                        answer_relevancy=.5, context_precision=.5, context_recall=.5,
                        cost_usd=None),
            EvalSummary(collection="care_knowledge", variant="with_qt", n=5, faithfulness=.5,
                        answer_relevancy=.5, context_precision=.5, context_recall=.5,
                        cost_usd=None)]
    md = render_report(rows)
    assert md.index("care_knowledge") < md.index("legal_knowledge") and "| – |" in md


def test_ragas_loads_with_shim():
    from scripts.eval_rag import load_ragas

    ragas = load_ragas()
    assert {"evaluate", "Faithfulness", "LangchainLLMWrapper"} <= set(ragas)


def test_default_judge_is_from_another_model_family(settings_stub):
    from scripts.eval_rag import default_judge, family

    s = settings_stub.model_copy(update={"model_private_data": "openai/gpt-4.1-mini",
                                         "model_cloud_standard": "google/gemini-3.5-flash-lite",
                                         "model_cloud_reasoning": "google/gemini-3.5-flash"})
    # care answers come from google (CLOUD_REASONING): the judge must not be google
    assert family(default_judge("care_knowledge", s)) == "openai"
    # legal answers come from openai (PRIVATE_DATA): the judge must not be openai
    assert family(default_judge("legal_knowledge", s)) == "google"


def test_report_shows_the_judge():
    md = render_report([EvalSummary(collection="care_knowledge", variant="with_qt", n=5,
                                    faithfulness=.5, answer_relevancy=.5, context_precision=.5,
                                    context_recall=.5, cost_usd=None,
                                    judge="openai/gpt-4.1-mini")])
    assert "`openai/gpt-4.1-mini`" in md
