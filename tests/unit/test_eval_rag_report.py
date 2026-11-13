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
