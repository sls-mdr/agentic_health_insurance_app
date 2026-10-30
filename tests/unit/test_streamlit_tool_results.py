import pytest
from streamlit.testing.v1 import AppTest

from tool_contracts import ToolResult

pytestmark = pytest.mark.unit


def harness(results):
    from streamlit_ui.views.tool_results import render_tool_results

    render_tool_results(results)


def test_next_steps_and_contact_points_render_as_tables():
    results = [
        ToolResult(tool_name="derive_next_steps", status="success", display="table",
                   facts={"steps": [{"key": "pflegeberatung", "title": "Beratung",
                                     "detail": "d", "legal_ref": "§ 7a SGB XI"}]}),
        ToolResult(tool_name="find_contact_point", status="success", display="table",
                   facts={"region": "Sachsen", "points": [
                       {"id": "CP-1", "name": "PSP", "kind": "pflegestuetzpunkt",
                        "phone": "0800", "url": "u"}]}),
    ]
    at = AppTest.from_function(harness, args=(results,)).run()
    assert not at.exception and len(at.dataframe) == 2
    assert list(at.dataframe[0].value.columns)[:2] == ["Schritt", "Rechtsgrundlage"]
