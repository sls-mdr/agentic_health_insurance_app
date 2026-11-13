from pathlib import Path

import pytest

from rag.chunking import KnowledgeDoc, chunk_document, load_documents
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
