from pathlib import Path

import pytest

from rag.chunking import KnowledgeDoc, assert_complete, chunk_document, load_documents
from rag.models import ChunkMetadata

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]


def prose_doc(text: str) -> KnowledgeDoc:
    return KnowledgeDoc(collection="care_knowledge", source="merkblatt_x", path=Path("x"),
                        url="u", title="Merkblatt X", as_of="2026-10-30", doc_type="leaflet",
                        text=text)


def test_legal_chunk_per_absatz():
    doc = KnowledgeDoc(collection="legal_knowledge", source="sgb10_37", path=Path("x"), url="u",
                       title="t", as_of="2026-10-30", doc_type="law",
                       text="## § 37 Bekanntgabe des Verwaltungsaktes (SGB X)\n(1) Erster.\n"
                            "(2) Zweiter.")
    chunks = chunk_document(doc, "openai/text-embedding-3-small")
    assert [c.metadata.section for c in chunks] == ["§ 37 Abs. 1 SGB X", "§ 37 Abs. 2 SGB X"]
    assert all(c.text.startswith("## § 37") for c in chunks)
    assert chunks[0].id == "legal_knowledge:sgb10_37:000"


def test_unnumbered_law_is_one_chunk_and_letter_absatz():
    doc = KnowledgeDoc(collection="care_knowledge", source="sgb11_7a", path=Path("x"), url="u",
                       title="t", as_of="d", doc_type="law",
                       text="## § 7a Pflegeberatung (SGB XI)\nPersonen haben Anspruch.\n")
    assert [c.metadata.section for c in chunk_document(doc, "m")] == ["§ 7a SGB XI"]
    doc2 = doc.model_copy(update={"text": "## § 37 X (SGB X)\n(2a) Elektronisch.\n"})
    assert chunk_document(doc2, "m")[0].metadata.section == "§ 37 Abs. 2a SGB X"


def test_prose_chunks_bounded_and_overlap():
    chunks = chunk_document(prose_doc("Absatz. " * 600), "m")
    assert all(len(c.text) <= 800 for c in chunks) and len(chunks) > 3


def test_prose_section_is_nearest_heading():
    text = "# Titel\n\nEinleitung.\n\n## Wer hat Anspruch?\n\n" + "Text über Anspruch. " * 60
    chunks = chunk_document(prose_doc(text), "m")
    assert chunks[0].metadata.section in ("Titel", "Wer hat Anspruch?")
    assert chunks[-1].metadata.section == "Wer hat Anspruch?"


def test_metadata_complete():
    c = chunk_document(prose_doc("Text " * 50), "m")[0]
    assert set(ChunkMetadata.model_fields) == set(c.metadata.model_dump())
    assert c.metadata.embedding_model == "m" and len(c.metadata.content_hash) == 64


def test_load_real_documents():
    docs = load_documents(ROOT / "knowledge/legal_knowledge")
    assert len(docs) >= 15 and all(d.collection == "legal_knowledge" for d in docs)
    law = next(d for d in docs if d.source == "sgg_84")
    assert law.doc_type == "law" and law.url.startswith("https://www.gesetze-im-internet.de")
    sections = [c.metadata.section for c in chunk_document(law, "m")]
    assert sections == ["§ 84 Abs. 1 SGG", "§ 84 Abs. 2 SGG"]


def law(text: str, source="sgb11_37") -> KnowledgeDoc:
    return KnowledgeDoc(collection="care_knowledge", source=source, path=Path("x"), url="u",
                        title="t", as_of="d", doc_type="law", text=text)


H = "## § 37 Pflegegeld (SGB XI)\n"


def test_continuation_line_stays_with_absatz():
    cs = chunk_document(law(H + "(1) Das Pflegegeld beträgt\n  1. 347 Euro,\n  2. 599 Euro.\n"
                                "(2) Zwei."), "m")
    assert [c.metadata.section for c in cs] == ["§ 37 Abs. 1 SGB XI", "§ 37 Abs. 2 SGB XI"]
    assert "  1. 347 Euro," in cs[0].text and "  2. 599 Euro." in cs[0].text


def test_hint_becomes_own_chunk_at_end_and_between():
    cs = chunk_document(law(H + "(1) Eins.\n(+++ Hinweis: Beträge ab 2025 +++)\n(2) Zwei.\n"), "m")
    assert [c.metadata.section for c in cs] == [
        "§ 37 Abs. 1 SGB XI", "§ 37 Hinweis SGB XI", "§ 37 Abs. 2 SGB XI"]
    assert cs[1].text == H + "(+++ Hinweis: Beträge ab 2025 +++)"


def test_text_before_first_absatz_is_own_chunk():
    cs = chunk_document(law(H + "Vorbemerkung.\n(1) Eins."), "m")
    assert [c.metadata.section for c in cs] == ["§ 37 SGB XI", "§ 37 Abs. 1 SGB XI"]


def test_unnumbered_law_with_list_is_one_chunk():
    cs = chunk_document(law(H + "Personen haben Anspruch auf\n  1. Beratung,\n  2. Hilfe."), "m")
    assert len(cs) == 1 and "  2. Hilfe." in cs[0].text


def test_assert_complete_detects_lost_line():
    cs = chunk_document(law(H + "(1) Eins."), "m")
    with pytest.raises(ValueError, match="sgb11_37"):
        assert_complete("sgb11_37", ["(1) Eins.", "verloren"], cs)


def test_real_laws_lose_nothing_and_gain_only_hints():
    for col in ("legal_knowledge", "care_knowledge"):
        for d in (d for d in load_documents(ROOT / "knowledge" / col) if d.doc_type == "law"):
            cs = chunk_document(d, "m")  # assert_complete runs inside
            assert sum("Hinweis" in c.metadata.section for c in cs) <= 1
    care = [c for d in load_documents(ROOT / "knowledge/care_knowledge") if d.doc_type == "law"
            for c in chunk_document(d, "m")]
    assert sum("Hinweis" in c.metadata.section for c in care) == 8


def long_list_absatz(n_items=4, item_len=500) -> str:
    items = "\n".join(f"  {i}. " + "x" * item_len + f" Punkt{i}" for i in range(1, n_items + 1))
    return (H + "(2) Maßgeblich sind folgende Bereiche:\n" + items + "\n    a) Unterpunkt\n"
            "Schlusssatz.")


def test_long_list_absatz_split_per_number():
    cs = chunk_document(law(long_list_absatz()), "m")
    assert [c.metadata.section for c in cs] == (
        [f"§ 37 Abs. 2 Nr. {i} SGB XI" for i in range(1, 5)] + ["§ 37 Abs. 2 SGB XI"])
    assert all(c.text.startswith(H + "(2) Maßgeblich sind folgende Bereiche:\n  ")
               for c in cs[:4])
    assert cs[3].text.endswith("    a) Unterpunkt")
    assert cs[4].text == H + "Schlusssatz."  # text after the list is its own chunk


def test_short_list_absatz_stays_one_chunk():
    cs = chunk_document(law(H + "(1) Das Pflegegeld beträgt\n  1. 347 Euro,\n  2. 599 Euro."), "m")
    assert len(cs) == 1


def test_long_absatz_without_list_stays_one_chunk():
    cs = chunk_document(law(H + "(1) " + "Wort " * 400), "m")
    assert [c.metadata.section for c in cs] == ["§ 37 Abs. 1 SGB XI"]


def test_indented_parenthesis_is_not_a_new_absatz():
    cs = chunk_document(law(H + "(1) Es gilt:\n  (2) kein Absatz, sondern Listentext"), "m")
    assert [c.metadata.section for c in cs] == ["§ 37 Abs. 1 SGB XI"]


def test_two_lists_in_one_absatz_get_own_lead_and_unique_sections():
    first = "\n".join(f"  {i}. Punktbereich {i}: " + "x" * 300 for i in range(1, 4))
    second = "\n".join(f"  {i}. Modul {i} mit {i}0 Prozent " + "y" * 300 for i in range(1, 4))
    cs = chunk_document(law(H + "(2) Es gibt Punktbereiche:\n" + first +
                            "\nDie Module werden gewichtet:\n" + second), "m")
    assert [c.metadata.section for c in cs] == (
        [f"§ 37 Abs. 2 Nr. {i} SGB XI" for i in range(1, 4)] +
        [f"§ 37 Abs. 2 Liste 2 Nr. {i} SGB XI" for i in range(1, 4)])
    assert "Die Module werden gewichtet:" not in cs[2].text
    assert cs[3].text.startswith(H + "Die Module werden gewichtet:\n  1. Modul 1")
