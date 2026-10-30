from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2] / "knowledge"


def test_every_knowledge_file_has_meta():
    files = list(ROOT.glob("*_knowledge/*.md"))
    assert files
    for md in files:
        meta = yaml.safe_load(md.with_suffix(".meta.yaml").read_text())
        assert {"url", "title", "as_of", "doc_type"} <= meta.keys(), md


def test_minimum_corpus():
    assert len(list((ROOT / "legal_knowledge").glob("*.md"))) >= 15
    assert len(list((ROOT / "care_knowledge").glob("*.md"))) >= 18


def test_leaflets_are_marked_fictional_and_sized():
    leaflets = list(ROOT.glob("*_knowledge/merkblatt_*.md"))
    assert len(leaflets) == 6
    for md in leaflets:
        text = md.read_text()
        assert text.startswith("FIKTIVES MERKBLATT – nur für Schulungszwecke"), md
        assert 400 <= len(text.split()) <= 1200, (md, len(text.split()))
