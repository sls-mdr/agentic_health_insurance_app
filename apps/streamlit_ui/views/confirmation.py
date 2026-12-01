import streamlit as st

from orchestrator_api.contracts import Confirmation


def _request(confirmation_id: str, decision: str) -> None:
    st.session_state.setdefault("decided", set()).add(confirmation_id)
    st.session_state["confirm_request"] = (confirmation_id, decision, {})


def render_confirmation(conf: Confirmation) -> None:
    """Approve/reject buttons for an action; disabled once a choice was made.
    Data reviews get an editable form instead."""
    if conf.kind == "data_review":
        from streamlit_ui.views.data_review import render_data_review

        render_data_review(conf)
        return
    decided = conf.confirmation_id in st.session_state.get("decided", set())
    with st.container(border=True):
        st.write(conf.summary)
        preview = conf.data.get("preview")
        if preview:  # e.g. the objection draft, shown in full before the decision
            st.markdown(preview)
        if conf.data.get("comparison"):  # before/after of a master-data change
            st.table(conf.data["comparison"])
        if conf.data.get("effect"):
            st.markdown(conf.data["effect"])
        shown = ("preview", "comparison", "effect")
        details = {k: v for k, v in conf.data.items() if k not in shown}
        if details:
            st.json(details, expanded=False)
        left, right = st.columns(2)
        left.button("Bestätigen", key=f"ok-{conf.confirmation_id}", type="primary",
                    disabled=decided, on_click=_request,
                    args=(conf.confirmation_id, "approve"))
        right.button("Ablehnen", key=f"no-{conf.confirmation_id}", disabled=decided,
                     on_click=_request, args=(conf.confirmation_id, "reject"))
