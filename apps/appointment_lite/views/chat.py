"""Chat page: history from the checkpointer, tool cards, confirmation dialog, cost, thumbs."""

import json
import logging

import streamlit as st
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage

from appointment_lite.controller import TurnResult, fact_label
from appointment_lite.feedback import FeedbackStore
from appointment_lite.ui_texts import UiLang, ui
from appointment_lite.views import AppContext, format_when

logger = logging.getLogger("appointment_lite.ui")

QUEUED = "queued_message"  # set by the help page


def _text(msg: AnyMessage) -> str:
    content = msg.content
    if isinstance(content, str):
        return content
    return " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)


# --- tool cards --------------------------------------------------------------------------


def _rows_practices(data: dict) -> list[dict]:
    return [
        {
            "ID": p.get("id"),
            "Name": p.get("name"),
            "District": p.get("district"),
            "Languages": ", ".join(p.get("languages") or []),
            "Accessible": p.get("accessible"),
            "Known": p.get("known"),
            "km": p.get("distance_km"),
        }
        for p in data.get("practices", [])
    ]


def _rows_slots(data: dict, lang: UiLang) -> list[dict]:
    return [
        {"Practice": s.get("practice_id"), "When": format_when(s["start"], lang)}
        for s in data.get("slots", [])
    ]


def _rows_travel(data: dict) -> list[dict]:
    return [
        {
            "Practice": opt.get("practice_id"),
            "Mode": leg.get("mode"),
            "Status": leg.get("status"),
            "Minutes": leg.get("duration_min"),
            "Transfers": leg.get("transfers"),
        }
        for opt in data.get("options", [])
        for leg in opt.get("legs", [])
    ]


def render_tool_card(msg: ToolMessage, lang: UiLang) -> None:
    """Compact card for one tool result (JSON content of the ToolMessage)."""
    try:
        data = json.loads(_text(msg))
    except (json.JSONDecodeError, TypeError):
        data = {"raw": _text(msg)}
    if not isinstance(data, dict):
        data = {"result": data}
    name = msg.name or ""
    try:
        title = ui(f"tool.{name}", lang)
    except KeyError:
        title = name or "tool"
    status = data.get("status")
    if "error" in data:
        st.caption(f"{title} · {ui('card.error', lang, code=data['error'])}")
    elif status == "rejected_by_user":
        st.caption(f"{title} · {ui('card.rejected', lang)}")
    elif name == "book_appointment" and status in ("booked", "already_booked"):
        when = format_when(data["when"], lang) if data.get("when") else ""
        st.success(ui("card.booked", lang, practice=data.get("practice", ""), when=when))
    elif name == "cancel_appointment" and status == "cancelled":
        when = format_when(data["when"], lang) if data.get("when") else ""
        st.success(ui("card.cancelled", lang, practice=data.get("practice", ""), when=when))
    elif name == "save_profile_fact":
        key = "card.fact_revoked" if status == "revoked" else "card.fact_saved"
        fact = fact_label(data.get("key", ""), data.get("value"), lang)
        st.success(ui(key, lang, fact=fact))
    elif name == "calculate_travel_options" and data.get("needs"):
        st.info(ui("card.needs_start", lang))
    else:
        with st.expander(title):
            rows = {
                "search_practices": lambda: _rows_practices(data),
                "search_appointments": lambda: _rows_slots(data, lang),
                "calculate_travel_options": lambda: _rows_travel(data),
            }.get(name)
            if rows is not None and rows():
                st.dataframe(rows(), hide_index=True, width="stretch")
            else:
                st.json(data, expanded=False)


# --- history -----------------------------------------------------------------------------


def _save_feedback(store: FeedbackStore, thread: str, message_id: str, model: str, key: str):
    value = st.session_state.get(key)
    if value is not None:  # st.feedback("thumbs"): 1 = up, 0 = down
        store.add(thread, message_id, 1 if value == 1 else -1, model)


def _answer_footer(ctx: AppContext, msg: AIMessage) -> None:
    cost = ctx.chat.answer_costs.get(msg.id)
    if cost is not None:
        st.caption(
            ui(
                "chat.cost",
                ctx.lang,
                cost=cost.cost_usd,
                inp=cost.input_tokens,
                out=cost.output_tokens,
            )
        )
    key = f"fb-{ctx.thread}-{msg.id}"
    st.feedback(
        "thumbs",
        key=key,
        on_change=_save_feedback,
        args=(ctx.feedback, ctx.thread, msg.id, ctx.cfg.model, key),
    )


def render_history(ctx: AppContext, messages: list[AnyMessage]) -> None:
    groups: list[tuple[str, list[AnyMessage]]] = []
    for msg in messages:
        if not isinstance(msg, HumanMessage | AIMessage | ToolMessage):
            continue
        role = "user" if isinstance(msg, HumanMessage) else "assistant"
        if groups and groups[-1][0] == role == "assistant":
            groups[-1][1].append(msg)
        else:
            groups.append((role, [msg]))
    for role, group in groups:
        with st.chat_message(role):
            for msg in group:
                if isinstance(msg, ToolMessage):
                    render_tool_card(msg, ctx.lang)
                    continue
                text = _text(msg)
                if text.strip():
                    st.markdown(text)
                if isinstance(msg, AIMessage) and not msg.tool_calls and text.strip():
                    _answer_footer(ctx, msg)


# --- confirmation ------------------------------------------------------------------------


def _answer(ctx: AppContext, approve: bool) -> None:
    try:
        ctx.chat.resume(approve, **ctx.who)
    except Exception:
        logger.exception("resume failed")
        st.session_state["chat_notice"] = ui("chat.error", ctx.lang)
    st.rerun()


def open_confirmation(ctx: AppContext, payload: dict) -> None:
    """st.dialog with the fixed confirmation text; the answer resumes the graph."""

    def body() -> None:
        st.markdown(payload.get("summary", ""))
        approve_col, reject_col = st.columns(2)
        if approve_col.button(ui("confirm.approve", ctx.lang), type="primary", key="cf-yes"):
            _answer(ctx, True)
        if reject_col.button(ui("confirm.reject", ctx.lang), key="cf-no"):
            _answer(ctx, False)

    st.dialog(ui("confirm.title", ctx.lang))(body)()


# --- page --------------------------------------------------------------------------------


def _notice(res: TurnResult, lang: UiLang) -> str | None:
    if res.status == "refused":
        return ui(f"guard.{res.code}", lang)
    if res.status == "no_model":
        return ui("chat.no_key", lang)
    return None


def render(ctx: AppContext) -> None:
    st.title(ui("app.title", ctx.lang))
    st.caption(ui("app.caption", ctx.lang))
    if not ctx.model_ready:
        st.info(ui("chat.no_key", ctx.lang))
    render_history(ctx, ctx.chat.messages(**ctx.who))
    notice = st.session_state.pop("chat_notice", None)
    if notice:
        with st.chat_message("assistant"):
            st.warning(notice)

    pending = ctx.chat.pending(**ctx.who)
    prompt = st.chat_input(
        ui("chat.placeholder", ctx.lang), disabled=pending is not None, key="chat_input"
    )
    if pending is not None:
        # no new message until the confirmation is answered (open tool calls otherwise)
        st.warning(ui("chat.pending", ctx.lang))
        st.button(ui("chat.show_confirmation", ctx.lang), key="cf-show")  # rerun reopens
        open_confirmation(ctx, pending)
        return
    text = st.session_state.pop(QUEUED, None) or prompt
    if not text:
        return
    with st.chat_message("user"):
        st.markdown(text)
    try:
        with st.spinner("…"):
            res = ctx.chat.send(
                text,
                person_id=ctx.person_id,
                session_id=ctx.session_id,
                tone=ctx.tone,
                cfg=ctx.cfg,
                model_ready=ctx.model_ready,
            )
    except Exception:
        logger.exception("chat turn failed")
        with st.chat_message("assistant"):
            st.warning(ui("chat.error", ctx.lang))
        return
    message = _notice(res, ctx.lang)
    if message:
        with st.chat_message("assistant"):
            st.warning(message)
        return
    st.rerun()  # history, cost and an open confirmation come from the checkpointer
