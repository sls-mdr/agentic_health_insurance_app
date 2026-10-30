import streamlit as st

from rag.models import Source


def source_line(s: Source) -> str:
    return (f"**[{s.number}]** [{s.title}]({s.url}) – {s.section}  \n"
            f"{s.excerpt} …  \n"
            f"_Stand: {s.as_of} · Relevanz: {s.score:.2f}_")


def render_sources(sources: list[Source]) -> None:
    if not sources:
        return
    with st.expander(f"Quellen ({len(sources)})"):
        for s in sources:
            st.markdown(source_line(s))
