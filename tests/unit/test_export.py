import csv
import io
import json

import pytest

from streamlit_ui.export import export_csv, export_filename, export_json, export_markdown
from tests.unit.ui_helpers import resp, src, tr

pytestmark = pytest.mark.unit


def test_json_roundtrip():
    data = json.loads(export_json("P001", [("Frage", resp(answer="Antwort"))]))
    assert data["turns"][0]["response"]["answer"] == "Antwort" and data["profile_id"] == "P001"
    assert data["turns"][0]["user"] == "Frage" and data["exported_at"]


def test_markdown_lists_sources():
    md = export_markdown("P001", [("Frage", resp(answer="A [1]",
                                                 sources=[src(1, title="§ 84 SGG",
                                                              url="https://x")]))])
    assert "**Sie:** Frage" in md and "[1] § 84 SGG – https://x" in md
    assert "**Assistent:** A [1]" in md and "fiktiv" in md


def test_csv_flattens_tool_facts():
    text = export_csv("P001", [("F", resp(tool_results=[tr("calculate_deadline",
                                                             {"deadline": "2026-04-07"})]))])
    assert text.startswith("﻿")
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿")), delimiter=";"))
    assert rows[0] == ["turn", "tool_name", "status", "key", "value"]
    assert rows[1] == ["1", "calculate_deadline", "success", "deadline", "2026-04-07"]


def test_csv_nested_and_list_keys():
    text = export_csv("P001", [("F", resp(tool_results=[tr("x", {"steps": [{"label": "a"}],
                                                                 "meta": {"n": 1}})]))])
    keys = [r[3] for r in csv.reader(io.StringIO(text.lstrip("﻿")), delimiter=";")][1:]
    assert keys == ["steps[0].label", "meta.n"]


def test_filename():
    from datetime import datetime

    assert export_filename("P001", "csv", datetime(2026, 10, 30, 9, 5)) == \
        "gespraech_P001_20261030-0905.csv"
