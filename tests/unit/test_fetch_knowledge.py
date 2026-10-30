from pathlib import Path

import pytest

from scripts.fetch_knowledge import html_to_law_markdown

pytestmark = pytest.mark.unit

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/gii_sgb10_37.html"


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
