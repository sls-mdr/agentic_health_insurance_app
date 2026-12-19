"""'My appointments': the person's bookings; cancel goes through the same confirmation."""

import streamlit as st

from appointment_lite.ui_texts import ui
from appointment_lite.views import AppContext, format_when, guarded
from appointments.models import AppointmentError

FLASH = "bookings_flash"
TARGET = "cancel_target"  # (person, booking id) while the dialog is open


def _confirm_cancel(ctx: AppContext, booking_id: str) -> None:
    try:
        summary = guarded(
            ctx.lang,
            ctx.engine.cancellation_summary,
            ctx.person_id,
            booking_id,
            ctx.lang,
            on_error=_dismiss,
        )
    except AppointmentError as exc:
        st.session_state.pop(TARGET, None)
        st.session_state[FLASH] = ui("bookings.not_possible", ctx.lang, code=exc.code)
        st.rerun()

    def body() -> None:
        st.markdown(summary)
        yes, no = st.columns(2)
        if yes.button(ui("confirm.approve", ctx.lang), type="primary", key="cx-yes"):
            st.session_state.pop(TARGET, None)
            result = guarded(
                ctx.lang, ctx.engine.cancel, ctx.person_id, booking_id, on_error=_dismiss
            )
            if "error" in result:
                text = ui("bookings.not_possible", ctx.lang, code=result["error"])
            else:
                text = ui("bookings.done", ctx.lang)
            st.session_state[FLASH] = text
            st.rerun()
        if no.button(ui("confirm.reject", ctx.lang), key="cx-no"):
            st.session_state.pop(TARGET, None)
            st.rerun()

    st.dialog(ui("confirm.title", ctx.lang), on_dismiss=_dismiss)(body)()


def _dismiss() -> None:
    st.session_state.pop(TARGET, None)


def render(ctx: AppContext) -> None:
    st.title(ui("bookings.title", ctx.lang))
    flash = st.session_state.pop(FLASH, None)
    if flash:
        st.info(flash)
    bookings = guarded(ctx.lang, ctx.engine.bookings, ctx.person_id)
    if not bookings:
        st.write(ui("bookings.empty", ctx.lang))
    for b in bookings:
        text, action = st.columns([5, 1])
        line = f"**{b['practice']}**  \n{format_when(b['start'], ctx.lang)}"
        if b["status"] == "cancelled":
            line += f" · _{ui('bookings.cancelled', ctx.lang)}_"
        text.markdown(line)
        if b["status"] == "booked" and action.button(
            ui("bookings.cancel", ctx.lang), key=f"cancel-{b['id']}"
        ):
            st.session_state[TARGET] = (ctx.person_id, b["id"])
    target = st.session_state.get(TARGET)
    if target is not None and target[0] == ctx.person_id:
        _confirm_cancel(ctx, target[1])
