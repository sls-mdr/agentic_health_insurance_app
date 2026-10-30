import streamlit as st

from orchestrator_api.contracts import Confirmation


def _request(confirmation_id: str, decision: str) -> None:
    st.session_state.setdefault("decided", set()).add(confirmation_id)
    st.session_state["confirm_request"] = (confirmation_id, decision)


def render_confirmation(conf: Confirmation) -> None:
    """Approve/reject buttons for an action; disabled once a choice was made."""
    if conf.kind != "action":
        return
    decided = conf.confirmation_id in st.session_state.get("decided", set())
    with st.container(border=True):
        st.write(conf.summary)
        if conf.data:
            st.json(conf.data, expanded=False)
        left, right = st.columns(2)
        left.button("Bestätigen", key=f"ok-{conf.confirmation_id}", type="primary",
                    disabled=decided, on_click=_request,
                    args=(conf.confirmation_id, "approve"))
        right.button("Ablehnen", key=f"no-{conf.confirmation_id}", disabled=decided,
                     on_click=_request, args=(conf.confirmation_id, "reject"))
