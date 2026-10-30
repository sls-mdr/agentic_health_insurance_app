import streamlit as st

from tool_contracts import ToolResult

LABELS = {
    "get_benefit_history": "Leistungen",
    "derive_next_steps": "Nächste Schritte (regelbasiert)",
    "find_contact_point": "Anlaufstellen",
    "request_callback": "Rückruf",
    "search_verified_health_information": "Gefundene Informationen",
    "calculate_deadline": "Fristberechnung (Rechenweg)",
    "extract_notice_content": "Angaben aus dem Bescheid",
    "create_objection_draft": "Widerspruchsentwurf",
}

REASONS = {"legal_remedy_unclear": "die Rechtsbehelfsbelehrung ist unklar",
           "no_start_date": "das Datum der Zustellung fehlt"}


def _render_deadline(facts: dict) -> None:
    steps = facts.get("steps") or []
    if steps:
        st.markdown("\n".join(f"{i}. {s['label']}: {s['value']}"
                               for i, s in enumerate(steps, start=1)))
    if facts.get("status") == "calculated" and facts.get("deadline"):
        from datetime import date

        end = date.fromisoformat(facts["deadline"]).strftime("%d.%m.%Y")
        st.markdown(f"**Fristende: {end}** ({facts.get('rule')})")
    else:
        st.markdown(f"**Fristende: nicht sicher bestimmbar** – "
                    f"{REASONS.get(facts.get('reason'), 'Angaben fehlen')}")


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
            if r.tool_name == "calculate_deadline" and r.status == "success":
                _render_deadline(r.facts)
                continue
            rows = _table(r) if r.status == "success" and r.display == "table" else None
            if rows:
                st.dataframe(rows, hide_index=True)
            else:
                st.json(r.facts or {"error_code": r.error_code})
