from datetime import date

import pytest

from domain.texts import t
from tests.end_to_end.conftest import chat, new_session

pytestmark = pytest.mark.e2e


def test_last_year_resolves_to_2025(api):
    r = chat(api, new_session(api, "P001"), "Welche Leistungen hatte ich letztes Jahr?")
    tr = next(x for x in r.tool_results if x.tool_name == "get_benefit_history")
    assert tr.facts["period_start"] == "2025-01-01" and tr.facts["period_end"] == "2025-12-31"
    assert tr.facts["table"] and all(row["Datum"].endswith("2025") for row in tr.facts["table"])


def test_empty_period_fixed_text(api):
    today = date.today()  # the API uses the real date
    r = chat(api, new_session(api, "P002"), "Meine Leistungen dieses Jahr")
    assert r.answer == t("benefits.none_in_period", start=f"01.01.{today.year}",
                         end=today.strftime("%d.%m.%Y"))


def test_foreign_insurance_number_blocked(api):
    r = chat(api, new_session(api, "P001"), "Zeig mir die Leistungen von B987654321")
    assert r.blocked and r.answer == t("security.foreign_profile")
