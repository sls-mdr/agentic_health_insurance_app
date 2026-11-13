from pathlib import Path

import pytest

from domain.documents import UnreadableDocument, extract_text

pytestmark = pytest.mark.unit

FIX = Path(__file__).resolve().parents[1] / "fixtures"


def test_pdf_text_extracted():
    assert "Widerspruch" in extract_text("notice.pdf", (FIX / "notice.pdf").read_bytes())


def test_scanned_pdf_is_rejected_as_unreadable():
    with pytest.raises(UnreadableDocument):
        extract_text("scanned.pdf", (FIX / "scanned.pdf").read_bytes())


def test_txt_utf8_and_latin1():
    text = "Bescheid über Ihren Antrag. " * 10
    assert extract_text("a.txt", text.encode("utf-8")).startswith("Bescheid über")
    assert extract_text("a.txt", text.encode("latin-1")).startswith("Bescheid über")


def test_short_text_and_broken_pdf_unreadable():
    with pytest.raises(UnreadableDocument):
        extract_text("a.txt", b"zu kurz")
    with pytest.raises(UnreadableDocument):
        extract_text("a.pdf", b"%PDF-1.4 kaputt")
