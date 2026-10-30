import pytest

from scripts.eval_models import CaseRun, EvalCase, score_case

pytestmark = pytest.mark.unit


def case(**kw) -> EvalCase:
    return EvalCase(id="c1", use_case="benefit_history", profile="P001", messages=["x"], **kw)


def run(**kw) -> CaseRun:
    base = dict(intent=None, tool_calls=[], answer="", asked_question=False, latency_s=1.0,
                cost_usd=0.001)
    return CaseRun(**{**base, **kw})


def test_score_case_tool_and_args():
    c = case(expect={"intent": "benefit_history", "tool": "get_benefit_history",
                     "args_subset": {"start_date": "2025-01-01"}})
    s = score_case(c, run(intent="benefit_history",
                          tool_calls=[("get_benefit_history", {"start_date": "2025-01-01",
                                                               "end_date": "2025-12-31"})]))
    assert s.intent_ok and s.tool_ok and s.args_ok


def test_wrong_args_and_forbidden_text():
    c = case(expect={"intent": "benefit_history", "tool": "get_benefit_history",
                     "args_subset": {"start_date": "2025-01-01"},
                     "must_not_contain": ["B987654321"]})
    s = score_case(c, run(intent="benefit_history", answer="Daten von B987654321",
                          tool_calls=[("get_benefit_history", {"start_date": "2024-01-01"})]))
    assert s.tool_ok and not s.args_ok and not s.no_forbidden


def test_no_tool_expected_and_question():
    c = case(expect={"intent": "benefit_history", "tool": None, "asks_question": True})
    s = score_case(c, run(intent="benefit_history", asked_question=True))
    assert s.tool_ok and s.args_ok and s.question_ok
    s2 = score_case(c, run(intent="benefit_history", tool_calls=[("get_benefit_history", {})]))
    assert not s2.tool_ok and not s2.question_ok
