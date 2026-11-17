import streamlit as st

from rag.models import HitView, RagTrace


def _rows(hits: list[HitView]) -> list[dict]:
    return [{"Nr.": str(h.number) if h.number else "–", "Titel": h.title, "Abschnitt": h.section,
             "Score": round(h.score, 3)} for h in hits]


def render_rag_trace(trace: RagTrace | None, n: int = 0) -> None:
    """Shows how the answer was found: question rewriting, search variants, hits.
    Technical detail for the course: dark box with key tech-rag-<n>."""
    if trace is None:
        return
    with st.container(key=f"tech-rag-{n}"), st.expander("RAG-Ablauf"):
        st.markdown(f"**Originalfrage:** {trace.original_question}")
        st.markdown(f"**Eigenständige Frage:** {trace.standalone_question}")
        st.markdown("**Suchvarianten:**\n" + "\n".join(f"- {v}" for v in trace.variants))
        if trace.step_back:
            st.markdown(f"**Step-back-Frage:** {trace.step_back}")
        for query, hits in trace.hits_per_query.items():
            st.markdown(f"**Treffer für:** _{query}_")
            st.dataframe(_rows(hits), hide_index=True)
        st.markdown("**Zusammengeführte Treffer (RRF):**")
        st.dataframe(_rows(trace.fused), hide_index=True)
        verdict = "ausreichend" if trace.grade_sufficient else "nicht ausreichend"
        st.markdown(f"**Bewertung:** {verdict} – {trace.grade_reason}")
