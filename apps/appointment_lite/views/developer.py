"""Developer settings (own page): model, temperature, max tokens, tool switches,
feedback summary, total cost and the tracing switch. A change starts a new thread
(app.py compares the agent config with the one of the current session)."""

from dataclasses import replace

import streamlit as st

from appointment_lite.controller import MODELS, AgentConfig
from appointment_lite.settings import configure_lite_tracing
from appointment_lite.ui_texts import ui
from appointment_lite.views import AppContext
from appointments.tools import TOOL_DEFS

CFG = "agent_cfg"
TRACING = "tracing_on"


def _set(field: str, widget: str) -> None:
    st.session_state[CFG] = replace(st.session_state[CFG], **{field: st.session_state[widget]})


def _set_tools() -> None:
    tools = frozenset(d.name for d in TOOL_DEFS if st.session_state.get(f"w_tool_{d.name}"))
    st.session_state[CFG] = replace(st.session_state[CFG], tools=tools)


def _toggle_tracing(ctx: AppContext) -> None:
    wanted = bool(st.session_state.get("w_tracing"))
    settings = ctx.settings.model_copy(update={"langsmith_tracing": wanted})
    st.session_state[TRACING] = configure_lite_tracing(settings)


def render(ctx: AppContext) -> None:
    cfg: AgentConfig = st.session_state[CFG]
    st.title(ui("dev.title", ctx.lang))
    st.caption(ui("dev.note", ctx.lang))

    st.selectbox(
        ui("dev.model", ctx.lang),
        MODELS,
        index=MODELS.index(cfg.model) if cfg.model in MODELS else 0,
        key="w_model",
        on_change=_set,
        args=("model", "w_model"),
    )
    st.slider(
        ui("dev.temperature", ctx.lang),
        0.0,
        1.0,
        value=float(cfg.temperature),
        step=0.05,
        key="w_temperature",
        on_change=_set,
        args=("temperature", "w_temperature"),
    )
    st.slider(
        ui("dev.max_tokens", ctx.lang),
        256,
        4096,
        value=int(cfg.max_tokens),
        step=128,
        key="w_max_tokens",
        on_change=_set,
        args=("max_tokens", "w_max_tokens"),
    )
    st.subheader(ui("dev.tools", ctx.lang))
    for d in TOOL_DEFS:
        st.checkbox(d.name, value=d.name in cfg.tools, key=f"w_tool_{d.name}", on_change=_set_tools)
    st.caption(ui("dev.thread", ctx.lang, thread=ctx.thread))

    st.subheader(ui("dev.feedback", ctx.lang))
    summary = ctx.feedback.summary()
    if not summary["count"]:
        st.write(ui("dev.feedback_none", ctx.lang))
    else:
        st.write(
            ui(
                "dev.feedback_summary",
                ctx.lang,
                count=summary["count"],
                share=summary["share_positive"],
            )
        )
        st.dataframe(
            [
                {"model": m, "count": v["count"], "share_positive": v["share_positive"]}
                for m, v in summary["by_model"].items()
            ],
            hide_index=True,
        )

    st.subheader(ui("dev.costs", ctx.lang))
    total = ctx.chat.costs.total
    st.write(
        ui(
            "dev.costs_value",
            ctx.lang,
            cost=total.cost_usd,
            inp=total.input_tokens,
            out=total.output_tokens,
        )
    )

    st.subheader(ui("dev.tracing", ctx.lang))
    on = bool(st.session_state.get(TRACING))
    st.toggle(
        ui("dev.tracing", ctx.lang),
        value=on,
        key="w_tracing",
        on_change=_toggle_tracing,
        args=(ctx,),
    )
    st.caption(
        ui("dev.tracing_on" if st.session_state.get(TRACING) else "dev.tracing_off", ctx.lang)
    )
