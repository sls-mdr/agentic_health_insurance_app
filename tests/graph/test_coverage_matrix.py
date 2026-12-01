"""Spec 8.2 coverage matrix: subgraph × required graph-test case → covering test (or n/a)."""

import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.graph

ITEMS = ("route", "clarification", "interrupt_before_effect", "resume_after_confirm",
         "abort_after_reject", "invalid_tool_call", "timeout", "crisis")
G = "tests/graph/"

COVERAGE: dict[str, dict[str, str]] = {
    "benefit_history": {
        "route": G + "test_main_graph_skeleton.py::test_benefit_question_runs_tool_and_answers",
        "clarification": G + "test_benefit_history.py::test_missing_period_asks_once_without_tool",
        "interrupt_before_effect": "n/a: read-only use case, no side-effect tool "
                                   "(mechanism: test_confirmation.py)",
        "resume_after_confirm": "n/a: read-only use case, nothing to confirm",
        "abort_after_reject": "n/a: read-only use case, nothing to reject",
        "invalid_tool_call": G + "test_tool_agent.py::test_second_invalid_call_aborts",
        "timeout": G + "test_tool_agent.py::test_timeout_never_retried",
        "crisis": G + "test_safety_node.py::test_crisis_short_circuits_without_model",
    },
    "care_guidance": {
        "route": G + "test_care_thin.py::test_care_question_returns_sources_and_scrubs_name",
        "clarification": G + "test_care_clarification.py::test_asks_for_role_first",
        "interrupt_before_effect": G + "test_care_callback.py::"
                                       "test_no_callback_without_confirmation",
        "resume_after_confirm": G + "test_care_callback.py::test_callback_after_approve",
        "abort_after_reject": G + "test_care_callback.py::test_reject_creates_nothing",
        "invalid_tool_call": G + "test_coverage_gaps.py::test_invalid_callback_call_is_corrected",
        "timeout": G + "test_coverage_gaps.py::test_contact_point_timeout_is_reported",
        "crisis": G + "test_coverage_gaps.py::test_crisis_mid_care_flow_short_circuits",
    },
    "notice_objection": {
        "route": G + "test_notice_extract.py::test_extraction_leads_to_data_review",
        "clarification": G + "test_notice_objection.py::test_missing_reason_asks_question",
        "interrupt_before_effect": G + "test_notice_objection.py::"
                                       "test_no_document_without_confirmation",
        "resume_after_confirm": G + "test_notice_extract.py::test_corrections_applied",
        "abort_after_reject": G + "test_coverage_gaps.py::"
                                  "test_reject_objection_draft_saves_nothing",
        "invalid_tool_call": "n/a: the flow calls its tools deterministically through the "
                             "registry, not via model tool calls",
        "timeout": G + "test_coverage_gaps.py::test_notice_extraction_timeout",
        "crisis": G + "test_coverage_gaps.py::test_crisis_mid_notice_flow_short_circuits",
    },
    "master_data_change": {
        "route": G + "test_master_data_change.py::test_comparison_then_confirmed_change",
        "clarification": G + "test_master_data_change.py::test_missing_part_is_named_and_completed",
        "interrupt_before_effect": G + "test_master_data_change.py::"
                                       "test_comparison_then_confirmed_change",
        "resume_after_confirm": G + "test_master_data_change.py::"
                                    "test_comparison_then_confirmed_change",
        "abort_after_reject": G + "test_master_data_change.py::test_rejected_draft_is_not_reused",
        "invalid_tool_call": G + "test_master_data_change.py::"
                                 "test_invalid_tool_arguments_give_fixed_text",
        "timeout": G + "test_master_data_change.py::test_tool_timeout_gives_fixed_text",
        "crisis": G + "test_master_data_change.py::test_crisis_mid_change_short_circuits",
    },
    "rag": {
        "route": "n/a: called by the use-case subgraphs, not routed",
        "clarification": G + "test_rag_graph.py::test_followup_is_contextualized_and_translated",
        "interrupt_before_effect": "n/a: retrieval only, no side effect",
        "resume_after_confirm": "n/a: retrieval only, nothing to confirm",
        "abort_after_reject": "n/a: retrieval only, nothing to reject",
        "invalid_tool_call": G + "test_rag_graph.py::test_invalid_citation_removed",
        "timeout": G + "test_coverage_gaps.py::test_rag_answer_timeout_gives_fixed_text",
        "crisis": "n/a: the safety node runs before any subgraph",
    },
}


def test_matrix_is_complete():
    for subgraph, cells in COVERAGE.items():
        assert set(cells) == set(ITEMS), subgraph
        assert all(v.strip() for v in cells.values()), subgraph


def test_every_referenced_test_exists():
    root = Path(__file__).resolve().parents[2]
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", "graph",
                          "tests/graph"], cwd=root, capture_output=True, text=True, check=True)
    collected = {line.strip() for line in out.stdout.splitlines() if "::" in line}
    refs = {v for cells in COVERAGE.values() for v in cells.values() if not v.startswith("n/a")}
    assert refs <= collected, sorted(refs - collected)
