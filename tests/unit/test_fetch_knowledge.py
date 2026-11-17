from pathlib import Path

import pytest

from scripts.fetch_knowledge import html_to_law_markdown

pytestmark = pytest.mark.unit

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/gii_sgb10_37.html"
LIST_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/gii_sgb11_37_list.html"


def test_law_html_to_markdown():
    md = html_to_law_markdown(FIXTURE.read_bytes().decode("iso-8859-1"), "SGB X")
    assert md.startswith("## § 37 Bekanntgabe des Verwaltungsaktes (SGB X)")
    assert "\n(1) " in md and "\n(2) " in md and "\n(2a) " in md
    assert "vierten Tag nach der Aufgabe zur Post" in md and "&#" not in md


def test_unnumbered_paragraph_kept_as_one_line():
    html = ('<span class="jnenbez">&#167; 7a</span><span class="jnentitel">Pflegeberatung'
            '</span><div class="jurAbsatz">Personen haben Anspruch auf Beratung.</div>')
    assert html_to_law_markdown(html, "SGB XI") == (
        "## § 7a Pflegeberatung (SGB XI)\nPersonen haben Anspruch auf Beratung.\n")


def test_info_page_drops_figures_and_copyright():
    from scripts.fetch_knowledge import html_to_info_markdown

    page = ("<main><h2>Pflegegeld</h2><p>Pflegegeld gibt es ab Pflegegrad 2.</p>"
            "<figure><img/><figcaption>Eine Frau im Park (Bildquelle: X/gettyimages)"
            "</figcaption></figure><p>© Copyright: Maskot / Getty Images</p></main>")
    md = html_to_info_markdown(page, "BMG")
    assert "Pflegegeld gibt es ab Pflegegrad 2." in md
    assert "Copyright" not in md and "Bildquelle" not in md


def test_list_items_become_indented_lines():
    md = html_to_law_markdown(LIST_FIXTURE.read_bytes().decode("iso-8859-1"), "SGB XI")
    assert "\n  1. 347 Euro für Pflegebedürftige des Pflegegrades 2,\n" in md
    assert "\n  4. 990 Euro für Pflegebedürftige des Pflegegrades 5.\n" in md


def test_no_glued_sentences_after_list():
    md = html_to_law_markdown(LIST_FIXTURE.read_bytes().decode("iso-8859-1"), "SGB XI")
    assert "Hilfsangebote.Die" not in md
    assert "\nDie Beratungsperson soll" in md


def test_nested_list_is_indented_deeper():
    html = ('<span class="jnenbez">§ 1</span><span class="jnentitel">T</span>'
            '<div class="jurAbsatz">(1) Es gilt: <dl><dt>1.</dt><dd><div>Eins: <dl><dt>a)</dt>'
            '<dd><div>klein a</div></dd></dl></div></dd></dl></div>')
    assert html_to_law_markdown(html, "X") == (
        "## § 1 T (X)\n(1) Es gilt:\n  1. Eins:\n    a) klein a\n")
