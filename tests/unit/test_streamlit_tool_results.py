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


# --- appointment tools --------------------------------------------------------------------

_MODE_NAMES = {"transit": "ÖPNV", "car": "Auto", "bike": "Fahrrad", "foot": "zu Fuß"}


def _all_text(at) -> str:
    parts = [m.value for m in at.markdown]
    parts += [c.value for c in at.caption]
    parts += [str(d.value.to_dict("records")) for d in at.dataframe]
    parts += [str(j.value) for j in at.json]
    return "\n".join(parts)


def _render(results):
    at = AppTest.from_function(harness, args=(results,)).run()
    assert not at.exception
    return at


def test_travel_card_marks_unavailable():
    facts = {"start": "home", "partial": True, "options": [
        {"practice_id": "PR-GP-01", "legs": [
            {"mode": "transit", "status": "ok", "duration_min": 27, "distance_km": 6.1,
             "transfers": 1, "lines": ["U3", "S1"]},
            {"mode": "bike", "status": "unavailable", "duration_min": None,
             "distance_km": None, "transfers": None, "lines": []}]}]}
    at = _render([ToolResult(tool_name="calculate_travel_options", status="success",
                             display="kv", facts=facts)])
    rows = at.dataframe[0].value.to_dict("records")
    by_mode = {r["Verkehrsmittel"]: r for r in rows}
    assert by_mode["ÖPNV"]["Minuten"] == "27" and by_mode["ÖPNV"]["Umstiege"] == "1"
    assert by_mode["ÖPNV"]["Linien"] == "U3, S1"
    assert by_mode["Fahrrad"]["Minuten"] == "nicht berechenbar"
    assert all("None" not in str(v) and "0" != str(v) for v in by_mode["Fahrrad"].values())


def test_travel_needs_start_location_is_a_hint():
    facts = {"needs": "start_location", "starts": ["home", "work"]}
    at = _render([ToolResult(tool_name="calculate_travel_options", status="success",
                             display="kv", facts=facts)])
    assert "Startort" in _all_text(at)


def test_search_practices_table_has_known_column():
    facts = {"specialty": "orthopaedics", "specialty_labels": ["Orthopädie"],
             "distance_from": "home", "practices": [
                 {"id": "PR-OR-01", "name": "Praxis Nord", "district": "Wandsbek",
                  "stop": "Wandsbek Markt", "languages": ["de", "en"], "accessible": True,
                  "known": True, "distance_km": 2.4},
                 {"id": "PR-OR-02", "name": "Praxis Süd", "district": "Altona",
                  "stop": "Altona", "languages": ["de"], "accessible": False,
                  "known": False, "distance_km": None}]}
    at = _render([ToolResult(tool_name="search_practices", status="success",
                             display="kv", facts=facts)])
    rows = at.dataframe[0].value.to_dict("records")
    assert [r["bekannt"] for r in rows] == ["ja", "–"]
    assert rows[0]["Praxis"] == "Praxis Nord" and rows[0]["Sprachen"] == "de, en"


def test_search_appointments_renders_local_time_for_iso_and_datetime():
    from datetime import datetime

    from appointments.slots import TZ

    start = datetime(2026, 11, 2, 9, 30, tzinfo=TZ)
    facts = {"time_of_day": None, "window_clipped": False, "slots": [
        {"slot_id": "PR-GP-01-202611020930", "practice_id": "PR-GP-01", "start": start},
        {"slot_id": "PR-GP-01-202611021030", "practice_id": "PR-GP-01",
         "start": "2026-11-02T09:30:00+00:00"}]}
    at = _render([ToolResult(tool_name="search_appointments", status="success",
                             display="kv", facts=facts)])
    rows = at.dataframe[0].value.to_dict("records")
    assert rows[0]["Zeit"] == "02.11.2026 09:30"
    assert rows[1]["Zeit"] == "02.11.2026 10:30"  # UTC converted to Europe/Berlin


@pytest.mark.parametrize("tool,status,expected", [
    ("book_appointment", "booked", "Gebucht"),
    ("book_appointment", "already_booked", "Bereits gebucht"),
    ("cancel_appointment", "cancelled", "Storniert"),
])
def test_booking_and_cancellation_cards(tool, status, expected):
    facts = {"booking_id": "B-1", "practice": "Praxis Nord", "practice_id": "PR-GP-01",
             "when": "2026-11-02T09:30:00+01:00", "status": status}
    at = _render([ToolResult(tool_name=tool, status="success", display="kv", facts=facts)])
    text = _all_text(at)
    assert expected in text and "Praxis Nord" in text and "02.11.2026 09:30" in text


def test_appointment_error_result_still_renders():
    at = _render([ToolResult(tool_name="book_appointment", status="error",
                             error_code="slot_taken")])
    assert "slot_taken" in _all_text(at)
