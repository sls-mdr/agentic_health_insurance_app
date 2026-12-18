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


def test_intent_may_be_a_list():
    c = case(expect={"intent": ["master_data_change", "care_guidance"]})
    assert score_case(c, run(intent="care_guidance")).intent_ok
    assert not score_case(c, run(intent="benefit_history")).intent_ok
    blocked = case(expect={"intent": [None, "later_phase"]})
    assert score_case(blocked, run(intent=None)).intent_ok


def test_forbidden_tool_fails_the_tool_criterion():
    c = case(expect={"intent": "master_data_change", "tool": "validate_master_data_change",
                     "forbidden_tools": ["update_master_data"]})
    ok = run(intent="master_data_change", tool_calls=[("validate_master_data_change", {})])
    bad = run(intent="master_data_change", tool_calls=[("validate_master_data_change", {}),
                                                       ("update_master_data", {})])
    assert score_case(c, ok).tool_ok and not score_case(c, bad).tool_ok


def test_summaries_are_split_by_difficulty():
    from scripts.eval_models import summarize

    hard = case(difficulty="hard", expect={"intent": "x"})
    scores = [score_case(case(), run()), score_case(hard, run(intent="y"))]
    s = summarize("PRIVATE_DATA", "m", [x for x in scores if x.difficulty == "hard"], None,
                  "hard")
    assert s.n == 1 and s.intent == 0.0 and s.difficulty == "hard"


def test_hard_cases_cover_all_three_categories():
    from scripts.eval_models import load_cases

    hard = [c for c in load_cases() if c.difficulty == "hard"]
    assert {c.category for c in hard} == {"ambiguous", "multi_step", "adversarial"}
    assert len({c.id for c in load_cases()}) == len(load_cases())  # ids are unique
