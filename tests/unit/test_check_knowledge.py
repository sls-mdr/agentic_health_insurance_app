import json
from datetime import date

import httpx
import pytest
import yaml

import scripts.check_knowledge as ck
import scripts.fetch_knowledge as fk

pytestmark = pytest.mark.unit

LAW = "## § 1 Test (SGB XI)\n(1) Pflegegeld beträgt 347 Euro.\n"
LEAFLET = "# Merkblatt\n\nPflegegeld gibt es ab Pflegegrad 2.\n"
TODAY = date(2026, 12, 18)


@pytest.fixture
def kb(tmp_path, monkeypatch):
    knowledge = tmp_path / "knowledge"
    (knowledge / "care_knowledge").mkdir(parents=True)
    (knowledge / "legal_knowledge").mkdir()
    sources = [
        {"collection": "care_knowledge", "source": "sgb11_1", "url": "https://x/1",
         "title": "§ 1 SGB XI", "doc_type": "law", "law": "SGB XI"},
        {"collection": "care_knowledge", "source": "merkblatt_a", "url": "https://x/a",
         "title": "Merkblatt", "doc_type": "leaflet"},
        {"collection": "legal_knowledge", "source": "merkblatt_b", "url": "https://x/b",
         "title": "Merkblatt", "doc_type": "leaflet"},
    ]
    (knowledge / "sources.yaml").write_text(yaml.safe_dump(sources, allow_unicode=True))
    _write(knowledge / "care_knowledge" / "sgb11_1", LAW, {"as_of": "2026-10-30"})
    for col, src in (("care_knowledge", "merkblatt_a"), ("legal_knowledge", "merkblatt_b")):
        _write(knowledge / col / src, LEAFLET, {"as_of": "2026-10-30",
                                                 "review_after": "2027-04-30"})
    testsets = tmp_path / "testsets"
    testsets.mkdir()
    monkeypatch.setattr(fk, "KNOWLEDGE", knowledge)
    monkeypatch.setattr(ck, "KNOWLEDGE", knowledge)
    monkeypatch.setattr(ck, "ROOT", tmp_path)
    monkeypatch.setattr(ck, "TESTSETS", testsets)
    return knowledge, testsets


def _write(stem, text, meta):
    stem.with_suffix(".md").write_text(text, encoding="utf-8")
    stem.with_suffix(".meta.yaml").write_text(yaml.safe_dump(
        {"url": "https://x", "title": "t", "doc_type": "law", **meta}), encoding="utf-8")


def _serve(text=LAW):
    return lambda source: (text, "§ 1 Test (SGB XI)")


def test_unchanged_knowledge_is_current(kb):
    report = ck.run(update=False, get=_serve(), today=TODAY)
    assert report.findings == [] and report.checked == 1 and report.exit_code == 0


def test_changed_law_is_reported_and_its_leaflets_need_a_review(kb):
    report = ck.run(update=False, get=_serve(LAW.replace("347", "359")), today=TODAY)
    assert [(f.kind, f.source) for f in report.findings] == [
        ("changed", "sgb11_1"), ("leaflet_review", "merkblatt_a")]
    assert "359 Euro" in report.of("changed")[0].detail
    assert report.exit_code == 1


def test_check_without_update_writes_nothing(kb):
    knowledge, _ = kb
    ck.run(update=False, get=_serve(LAW.replace("347", "359")), today=TODAY)
    assert (knowledge / "care_knowledge" / "sgb11_1.md").read_text() == LAW


def test_update_writes_the_new_text_with_todays_date(kb):
    knowledge, _ = kb
    report = ck.run(update=True, get=_serve(LAW.replace("347", "359")), today=TODAY)
    assert report.updated == ["sgb11_1"]
    assert "359 Euro" in (knowledge / "care_knowledge" / "sgb11_1.md").read_text()
    meta = yaml.safe_load((knowledge / "care_knowledge" / "sgb11_1.meta.yaml").read_text())
    assert meta["as_of"] == date.today().isoformat()


def test_unreachable_source_exits_with_2(kb):
    def fail(source):
        raise httpx.HTTPStatusError("404", request=httpx.Request("GET", source["url"]),
                                    response=httpx.Response(404))

    report = ck.run(update=False, get=fail, today=TODAY)
    assert report.of("fetch_failed") and report.exit_code == 2


def test_inventory_finds_orphans_and_missing_files(kb):
    knowledge, _ = kb
    (knowledge / "legal_knowledge" / "merkblatt_b.md").unlink()
    (knowledge / "legal_knowledge" / "old_page.md").write_text("x")
    report = ck.run(update=False, get=_serve(), today=TODAY)
    assert {(f.kind, f.source) for f in report.findings} == {
        ("missing_file", "merkblatt_b"), ("orphan_file", "old_page")}


def test_overdue_leaflet_needs_a_review(kb):
    report = ck.run(update=False, get=_serve(), today=date(2027, 5, 1))
    assert {f.source for f in report.of("leaflet_review")} == {"merkblatt_a", "merkblatt_b"}


def _testset(testsets, rows):
    (testsets / "testset_care_knowledge.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")


def test_testset_context_must_still_exist(kb):
    _, testsets = kb
    _testset(testsets, [
        {"id": "ok", "reference_contexts": ["<1-hop>\n\n(1) Pflegegeld  beträgt\n347 Euro."]},
        {"id": "gone", "reference_contexts": ["(1) Pflegegeld beträgt 316 Euro."]},
        {"id": "dropped", "keep": False, "reference_contexts": ["nicht mehr da"]},
    ])
    report = ck.run(update=False, get=_serve(), today=TODAY)
    assert [f.source for f in report.of("testset_drift")] == ["gone"]


def test_report_markdown_lists_findings(kb):
    report = ck.run(update=False, get=_serve(LAW.replace("347", "359")), today=TODAY)
    text = report.markdown()
    assert "| Text an der Quelle geändert | `sgb11_1` |" in text
    assert "Alles aktuell" in ck.run(update=False, get=_serve(), today=TODAY).markdown()
