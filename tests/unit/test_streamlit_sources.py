import pytest
from streamlit.testing.v1 import AppTest

from rag.models import HitView, RagTrace, Source

pytestmark = pytest.mark.unit


def src(n: int, url: str = "https://example.org") -> Source:
    return Source(number=n, title=f"§ 7a Pflegeberatung (SGB XI) {n}", url=url, excerpt="Text",
                  score=0.8123, as_of="2026-10-30", collection="care_knowledge",
                  section="§ 7a Abs. 1 SGB XI")


def render_sources_harness(sources):
    from streamlit_ui.views.sources import render_sources

    render_sources(sources)


def render_trace_harness(trace):
    from streamlit_ui.views.rag_view import render_rag_trace

    render_rag_trace(trace)


def test_sources_view_renders_links():
    at = AppTest.from_function(render_sources_harness, args=(
        [src(1, url="https://www.gesetze-im-internet.de/sgb_11/__7a.html")],)).run()
    assert not at.exception
    assert "gesetze-im-internet.de" in at.markdown[0].value and "0.81" in at.markdown[0].value


def test_rag_view_shows_variants():
    trace = RagTrace(original_question="Was ist das?",
                     standalone_question="Was ist Pflegeberatung?",
                     variants=["a", "b", "c"], step_back=None,
                     hits_per_query={"a": [HitView(number=1, title="T", section="S", score=.7),
                                           HitView(number=None, title="U", section="S",
                                                   score=.4)]},
                     fused=[HitView(number=1, title="T", section="S", score=.7)],
                     grade_sufficient=True, grade_reason="ok")
    at = AppTest.from_function(render_trace_harness, args=(trace,)).run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    assert "Was ist Pflegeberatung?" in text and "b" in text


def test_rag_rows_have_one_type_per_column():
    from streamlit_ui.views.rag_view import _rows

    rows = _rows([HitView(number=1, title="T", section="S", score=.7),
                  HitView(number=None, title="U", section="S", score=.4)])
    assert {type(r["Nr."]) for r in rows} == {str}
