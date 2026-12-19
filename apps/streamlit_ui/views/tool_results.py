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
    "search_practices": "Gefundene Praxen",
    "calculate_travel_options": "Fahrzeiten",
    "search_appointments": "Freie Termine",
    "book_appointment": "Terminbuchung",
    "cancel_appointment": "Terminstornierung",
}

MODE_LABELS = {"transit": "ÖPNV", "car": "Auto", "bike": "Fahrrad", "foot": "zu Fuß"}
START_LABELS = {"home": "Zuhause", "work": "Arbeit"}
BOOKING_STATUS = {"booked": "Gebucht", "already_booked": "Bereits gebucht",
                  "cancelled": "Storniert"}
NOT_COMPUTABLE = "nicht berechenbar"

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


def _local(value) -> str:
    """A datetime or ISO string as readable Europe/Berlin local time."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    tz = ZoneInfo("Europe/Berlin")
    try:
        dt = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    dt = dt.replace(tzinfo=tz) if dt.tzinfo is None else dt.astimezone(tz)
    return dt.strftime("%d.%m.%Y %H:%M")


def _render_practices(facts: dict) -> None:
    rows = [{"Praxis": p["name"], "Stadtteil": p.get("district", "–"),
             "Haltestelle": p.get("stop", "–"),
             "Entfernung": "–" if p.get("distance_km") is None else f"{p['distance_km']} km",
             "Sprachen": ", ".join(p.get("languages") or []) or "–",
             "barrierefrei": "ja" if p.get("accessible") else "–",
             "bekannt": "ja" if p.get("known") else "–"}
            for p in facts.get("practices") or []]
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.caption("Keine Praxen gefunden.")


def _render_travel(facts: dict) -> None:
    if facts.get("needs") == "start_location":
        starts = ", ".join(START_LABELS.get(s, s) for s in facts.get("starts") or [])
        st.markdown(f"Startort fehlt – bitte wählen: {starts}")
        return
    st.caption(f"Start: {START_LABELS.get(facts.get('start'), facts.get('start') or '–')}")
    rows = []
    for option in facts.get("options") or []:
        for leg in option.get("legs") or []:
            ok = leg.get("status") == "ok" and leg.get("duration_min") is not None
            rows.append({
                "Praxis": option["practice_id"],
                "Verkehrsmittel": MODE_LABELS.get(leg["mode"], leg["mode"]),
                "Minuten": str(leg["duration_min"]) if ok else NOT_COMPUTABLE,
                "Umstiege": str(leg["transfers"]) if ok and leg.get("transfers") is not None
                else "–",
                "Linien": ", ".join(leg.get("lines") or []) if ok else "–"})
    if rows:
        st.dataframe(rows, hide_index=True)
    if facts.get("partial"):
        st.caption("Für einzelne Verkehrsmittel ist keine Zeit berechenbar; "
                   "es gibt keine Schätzung.")


def _render_slots(facts: dict) -> None:
    rows = [{"Zeit": _local(s["start"]), "Praxis": s["practice_id"], "Termin-ID": s["slot_id"]}
            for s in facts.get("slots") or []]
    if rows:
        st.dataframe(rows, hide_index=True)
    else:
        st.caption("Keine freien Termine im Zeitraum.")
    if facts.get("window_clipped"):
        st.caption("Der Suchzeitraum wurde auf die nächsten 14 Tage begrenzt.")


def _render_booking(facts: dict) -> None:
    st.markdown(f"**{BOOKING_STATUS.get(facts.get('status'), facts.get('status'))}**: "
                f"{facts.get('practice')} am {_local(facts.get('when'))}")
    st.caption(f"Buchungsnummer {facts.get('booking_id')}")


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
            if r.status == "success":
                appointment = {"search_practices": _render_practices,
                               "calculate_travel_options": _render_travel,
                               "search_appointments": _render_slots,
                               "book_appointment": _render_booking,
                               "cancel_appointment": _render_booking}.get(r.tool_name)
                if appointment:
                    appointment(r.facts)
                    continue
            rows = _table(r) if r.status == "success" and r.display == "table" else None
            if rows:
                st.dataframe(rows, hide_index=True)
            else:
                st.json(r.facts or {"error_code": r.error_code})
