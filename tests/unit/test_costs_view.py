import pytest
from streamlit.testing.v1 import AppTest

from streamlit_ui.views.costs import session_totals
from tests.unit.ui_helpers import resp, u

pytestmark = pytest.mark.unit


def test_session_totals_ignore_missing_cost():
    h = [resp(usage=[u(10, 5, 0.001), u(3, 1, None)]), resp(usage=None)]
    assert session_totals(h) == (19, 0.001)


def details_harness(response):
    from streamlit_ui.views.costs import render_details

    render_details(response)


def test_details_table_shows_dash_for_missing_cost():
    at = AppTest.from_function(details_harness,
                               args=(resp(usage=[u(10, 5, 0.00123), u(3, 1, None)]),)).run()
    assert not at.exception
    df = at.dataframe[0].value
    assert list(df["Kosten (USD)"]) == ["0.00123", "–"]
