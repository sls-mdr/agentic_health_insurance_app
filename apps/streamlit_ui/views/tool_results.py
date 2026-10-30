import streamlit as st

from tool_contracts import ToolResult

LABELS = {
    "get_benefit_history": "Leistungen",
    "derive_next_steps": "Nächste Schritte (regelbasiert)",
    "find_contact_point": "Anlaufstellen",
    "request_callback": "Rückruf",
    "search_verified_health_information": "Gefundene Informationen",
}


def _table(result: ToolResult) -> list[dict] | None:
    facts = result.facts
    if result.tool_name == "derive_next_steps":
        return [{"Schritt": s["title"], "Rechtsgrundlage": s.get("legal_ref") or "–",
                 "Erläuterung": s["detail"]} for s in facts.get("steps", [])]
    if result.tool_name == "find_contact_point":
        return [{"Name": p["name"], "Art": p["kind"], "Telefon": p["phone"], "Link": p["url"]}
                for p in facts.get("points", [])]
    if facts.get("items"):
        return facts["items"]
    return None


def render_tool_results(results: list[ToolResult]) -> None:
    if not results:
        return
    with st.expander("Tool-Ergebnisse"):
        for r in results:
            st.caption(f"{LABELS.get(r.tool_name, r.tool_name)} – {r.status}")
            rows = _table(r) if r.status == "success" and r.display == "table" else None
            if rows:
                st.dataframe(rows, hide_index=True)
            else:
                st.json(r.facts or {"error_code": r.error_code})
