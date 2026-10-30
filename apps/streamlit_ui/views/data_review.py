"""Form for checking and correcting the data read from a notice (Story 5)."""

from datetime import date

import streamlit as st

from orchestrator_api.contracts import Confirmation

DATE_FIELDS = ("notice_date", "dispatch_date", "received_date")
DATE_LABELS = {"notice_date": "Datum des Bescheids", "dispatch_date": "Zur Post gegeben am",
               "received_date": "Bei Ihnen angekommen am"}
REMEDY = {"present": "vorhanden", "missing": "fehlt", "unclear": "unklar"}


def _norm(value) -> str | None:
    if isinstance(value, date):
        return value.isoformat()
    return value or None


def diff_corrections(original: dict, edited: dict) -> dict:
    """Only changed fields; dates as ISO strings."""
    return {k: _norm(v) for k, v in edited.items() if _norm(v) != _norm(original.get(k))}


def _request(confirmation_id: str, decision: str, corrections: dict) -> None:
    st.session_state.setdefault("decided", set()).add(confirmation_id)
    st.session_state["confirm_request"] = (confirmation_id, decision, corrections)


def render_data_review(conf: Confirmation) -> None:
    fields = conf.data.get("fields") or {}
    decided = conf.confirmation_id in st.session_state.get("decided", set())
    with st.form(key=f"review-{conf.confirmation_id}"):
        st.write(conf.summary)
        edited = {"decision": st.text_area("Entscheidung", fields.get("decision") or "",
                                           disabled=decided)}
        for key in DATE_FIELDS:
            value = fields.get(key)
            edited[key] = st.date_input(DATE_LABELS[key],
                                        value=date.fromisoformat(value) if value else None,
                                        format="DD.MM.YYYY", disabled=decided)
        options = list(REMEDY)
        current = fields.get("legal_remedy_status") or "unclear"
        edited["legal_remedy_status"] = st.selectbox(
            "Rechtsbehelfsbelehrung", options, index=options.index(current),
            format_func=REMEDY.get, disabled=decided)
        left, right = st.columns(2)
        ok = left.form_submit_button("Angaben bestätigen", type="primary", disabled=decided)
        cancel = right.form_submit_button("Abbrechen", disabled=decided)
    if ok:
        _request(conf.confirmation_id, "approve", diff_corrections(fields, edited))
        st.rerun()
    elif cancel:
        _request(conf.confirmation_id, "reject", {})
        st.rerun()
