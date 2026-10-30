from datetime import date

import pytest
from streamlit.testing.v1 import AppTest

from streamlit_ui.views.data_review import diff_corrections

pytestmark = pytest.mark.unit


def test_diff_corrections_only_changed():
    assert diff_corrections({"received_date": None, "decision": "A"},
                            {"received_date": date(2026, 10, 16), "decision": "A"}) \
        == {"received_date": "2026-10-16"}


def test_diff_corrections_same_date_string_unchanged():
    assert diff_corrections({"notice_date": "2026-10-12"},
                            {"notice_date": date(2026, 10, 12)}) == {}


def form_harness(conf):
    from streamlit_ui.views.data_review import render_data_review

    render_data_review(conf)


def deadline_harness(result):
    from streamlit_ui.views.tool_results import render_tool_results

    render_tool_results([result])


def test_review_form_renders_fields():
    from orchestrator_api.contracts import Confirmation

    conf = Confirmation(confirmation_id="c", kind="data_review", summary="Bitte prüfen",
                        data={"fields": {"decision": "Ablehnung", "notice_date": "2026-10-12",
                                         "dispatch_date": "2026-10-12", "received_date": None,
                                         "legal_remedy_status": "present"}})
    at = AppTest.from_function(form_harness, args=(conf,)).run()
    assert not at.exception
    assert len(at.date_input) == 3 and at.selectbox[0].value == "present"
    assert [b.label for b in at.button] == ["Angaben bestätigen", "Abbrechen"]


def test_deadline_renders_rechenweg():
    from tool_contracts import ToolResult

    result = ToolResult(tool_name="calculate_deadline", status="success", display="kv", facts={
        "status": "calculated", "deadline": "2026-11-16", "rule": "§ 84 Abs. 1 SGG",
        "reason": None, "steps": [{"label": "Aufgabe zur Post", "value": "Montag, 12.10.2026"},
                                  {"label": "Fristende", "value": "Montag, 16.11.2026"}]})
    at = AppTest.from_function(deadline_harness, args=(result,)).run()
    text = " ".join(m.value for m in at.markdown)
    assert not at.exception and "1. Aufgabe zur Post" in text and "16.11.2026" in text
