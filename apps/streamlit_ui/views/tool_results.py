import streamlit as st

from domain.master_data import MasterDataField, comparison_rows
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
    "get_insured_profile": "Gespeicherte Stammdaten",
    "validate_master_data_change": "Prüfung der Änderung",
    "update_master_data": "Gespeicherte Änderung",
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


def _eur(value) -> str:
    from decimal import Decimal

    from domain.benefits import eur

    return f"{eur(Decimal(str(value)))} €"


def _render_benefits(facts: dict) -> None:
    left, right = st.columns(2)
    left.metric("Leistungen", str(facts.get("count", 0)))
    right.metric("Summe", _eur(facts.get("total_eur", 0)))
    if facts.get("end_clipped"):
        st.caption("Der Zeitraum endet heute; zukünftige Daten gibt es nicht.")
    if facts.get("table"):
        st.dataframe(facts["table"], hide_index=True)
    for group in facts.get("groups") or []:
        with st.expander(f"{group['category']}: {group['count']} × {_eur(group['total_eur'])}"):
            rows = [{"Datum": i["date"], "Leistung": i["description"],
                     "Betrag": _eur(i["amount_eur"])} for i in group.get("items") or []]
            if rows:
                st.dataframe(rows, hide_index=True)


def _table(result: ToolResult) -> list[dict] | None:
    facts = result.facts
    if result.tool_name == "derive_next_steps":
        return [{"Schritt": s["title"], "Rechtsgrundlage": s.get("legal_ref") or "–",
                 "Erläuterung": s["detail"]} for s in facts.get("steps", [])]
    if result.tool_name == "find_contact_point":
        return [{"Name": p["name"], "Art": p["kind"], "Telefon": p["phone"], "Link": p["url"]}
                for p in facts.get("points", [])]
    if result.tool_name == "get_insured_profile":
        return [{"Angabe": row["Angabe"], "Wert": row["Bisher"]}
                for field, value in facts.get("values", {}).items()
                for row in comparison_rows(MasterDataField(field), value, {})]
    if result.tool_name in ("validate_master_data_change", "update_master_data"):
        if not facts.get("after"):
            return None
        return comparison_rows(MasterDataField(facts["field"]), facts["before"], facts["after"])
    if facts.get("items"):
        return facts["items"]
    return None


def render_tool_results(results: list[ToolResult]) -> None:
    if not results:
        return
    with st.container(border=True):
        st.markdown("**Tool-Ergebnisse**")
        for r in results:
            st.caption(f"{LABELS.get(r.tool_name, r.tool_name)} – {r.status}")
            if r.tool_name == "get_benefit_history" and r.status == "success":
                _render_benefits(r.facts)
                continue
            if r.tool_name == "calculate_deadline" and r.status == "success":
                _render_deadline(r.facts)
                continue
            rows = _table(r) if r.status == "success" and r.display == "table" else None
            if rows:
                st.dataframe(rows, hide_index=True)
            else:
                st.json(r.facts or {"error_code": r.error_code})
