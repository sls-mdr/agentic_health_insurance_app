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


def test_benefit_overview_metrics_table_and_groups():
    facts = {"count": 2, "total_eur": "920.00", "period_start": "2025-01-01",
             "period_end": "2025-12-31", "end_clipped": False,
             "table": [{"Datum": "01.02.2025", "Bereich": "Arznei", "Betrag": "20,00"},
                       {"Datum": "01.04.2025", "Bereich": "Krankenhaus", "Betrag": "900,00"}],
             "groups": [{"category": "Krankenhaus", "count": 1, "total_eur": "900.00",
                         "items": []},
                        {"category": "Arznei", "count": 1, "total_eur": "20.00", "items": []}]}
    results = [ToolResult(tool_name="get_benefit_history", status="success", display="table",
                          facts=facts)]
    at = AppTest.from_function(harness, args=(results,)).run()
    assert not at.exception
    assert [m.value for m in at.metric] == ["2", "920,00 €"]
    assert len(at.dataframe) == 1
    labels = [e.label for e in at.expander]
    assert "Krankenhaus: 1 × 900,00 €" in labels


def test_master_data_results_render_as_tables():
    old, new = {"value": "divers"}, {"value": "weiblich"}
    results = [
        ToolResult(tool_name="get_insured_profile", status="success", display="table",
                   facts={"values": {"gender_entry": old}}),
        ToolResult(tool_name="update_master_data", status="success", display="table",
                   facts={"field": "gender_entry", "before": old, "after": new}),
    ]
    at = AppTest.from_function(harness, args=(results,)).run()
    assert not at.exception
    stored, changed = (d.value.to_dict("records") for d in at.dataframe)
    assert stored == [{"Angabe": "Geschlechtseintrag", "Wert": "divers"}]
    assert changed == [{"Angabe": "Geschlechtseintrag", "Bisher": "divers", "Neu": "weiblich"}]
