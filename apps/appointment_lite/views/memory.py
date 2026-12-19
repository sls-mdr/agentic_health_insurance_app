"""'What I remember': current facts, history per fact, revoke after a confirmation."""

from typing import get_args

import streamlit as st

from appointment_lite.controller import fact_label
from appointment_lite.ui_texts import ui
from appointment_lite.views import AppContext, format_when, guarded
from appointments.models import FactKey

FLASH = "memory_flash"
TARGET = "revoke_target"  # (person, key, value) while the dialog is open


def _confirm_revoke(ctx: AppContext, key: str, value: str) -> None:
    def body() -> None:
        st.markdown(ctx.engine.revoke_summary(ctx.person_id, key, value, ctx.lang))
        yes, no = st.columns(2)
        if yes.button(ui("confirm.approve", ctx.lang), type="primary", key="rv-yes"):
            st.session_state.pop(TARGET, None)
            result = guarded(
                ctx.lang, ctx.engine.revoke_fact, ctx.person_id, key, value, on_error=_dismiss
            )
            ok = result.get("status") == "revoked"
            st.session_state[FLASH] = ui("memory.forgotten" if ok else "memory.stale", ctx.lang)
            st.rerun()
        if no.button(ui("confirm.reject", ctx.lang), key="rv-no"):
            st.session_state.pop(TARGET, None)
            st.rerun()

    st.dialog(ui("confirm.title", ctx.lang), on_dismiss=_dismiss)(body)()


def _dismiss() -> None:
    st.session_state.pop(TARGET, None)


def render(ctx: AppContext) -> None:
    st.title(ui("memory.title", ctx.lang))
    flash = st.session_state.pop(FLASH, None)
    if flash:
        st.info(flash)
    facts = guarded(ctx.lang, ctx.engine.facts, ctx.person_id)
    if not facts:
        st.write(ui("memory.empty", ctx.lang))
    for fact in facts:
        text, action = st.columns([5, 1])
        since = ui(
            "memory.since",
            ctx.lang,
            date=format_when(fact["valid_from"], ctx.lang),
            source=ui(f"source.{fact['source']}", ctx.lang),
        )
        text.markdown(f"**{fact_label(fact['key'], fact['value'], ctx.lang)}**  \n{since}")
        if action.button(ui("memory.forget", ctx.lang), key=f"forget-{fact['key']}"):
            st.session_state[TARGET] = (ctx.person_id, fact["key"], fact["value"])
    target = st.session_state.get(TARGET)
    if target is not None and target[0] == ctx.person_id:
        _confirm_revoke(ctx, target[1], target[2])

    st.subheader(ui("memory.history", ctx.lang))
    for key in get_args(FactKey):
        history = guarded(ctx.lang, ctx.engine.fact_history, ctx.person_id, key)
        if not history:
            continue
        with st.expander(key):
            st.dataframe(
                [
                    {
                        ui("memory.col.value", ctx.lang): fact_label(key, h["value"], ctx.lang),
                        ui("memory.col.from", ctx.lang): format_when(h["valid_from"], ctx.lang),
                        ui("memory.col.to", ctx.lang): (
                            format_when(h["valid_to"], ctx.lang) if h["valid_to"] else ""
                        ),
                        ui("memory.col.source", ctx.lang): ui(f"source.{h['source']}", ctx.lang),
                    }
                    for h in history
                ],
                hide_index=True,
                width="stretch",
            )
