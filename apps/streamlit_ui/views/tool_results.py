import streamlit as st

from tool_contracts import ToolResult


def render_tool_results(results: list[ToolResult]) -> None:
    if not results:
        return
    with st.expander("Tool-Ergebnisse"):
        for r in results:
            st.caption(f"{r.tool_name} – {r.status}")
            if r.display == "table" and r.facts.get("items"):
                st.dataframe(r.facts["items"], hide_index=True)
            else:
                st.json(r.facts or {"error_code": r.error_code})
