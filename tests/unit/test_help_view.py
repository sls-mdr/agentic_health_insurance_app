import pytest

from streamlit_ui.views.help import help_entries

pytestmark = pytest.mark.unit


def test_help_has_three_examples_per_use_case():
    entries = help_entries()
    assert {e.use_case for e in entries} == {"benefit_history", "notice_objection",
                                             "care_guidance", "master_data_change"}
    assert all(len(e.examples) == 3 and e.title and e.description for e in entries)
