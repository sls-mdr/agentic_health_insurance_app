import streamlit as st

from orchestrator_api.contracts import ChatResponse
from streamlit_ui.views.steps import step_line


def session_totals(history: list[ChatResponse]) -> tuple[int, float]:
    tokens, cost = 0, 0.0
    for response in history:
        if response.usage is None:
            continue
        for call in response.usage.calls:
            tokens += call.prompt_tokens + call.completion_tokens
            cost += call.cost_usd or 0.0
    return tokens, round(cost, 10)


def render_details(response: ChatResponse) -> None:
    """Per message: one row per model call, then the graph steps with durations."""
    with st.expander("Details"):
        if response.usage and response.usage.calls:
            st.dataframe([{
                "Rolle": c.role.value, "Modell": c.model, "Zweck": c.purpose,
                "Prompt-Tokens": c.prompt_tokens, "Antwort-Tokens": c.completion_tokens,
                "Kosten (USD)": f"{c.cost_usd:.5f}" if c.cost_usd is not None else "–",
            } for c in response.usage.calls], hide_index=True)
        for step in response.steps:
            st.write(step_line(step))


def render_session_costs(history: list[ChatResponse]) -> None:
    tokens, cost = session_totals(history)
    left, right = st.sidebar.columns(2)
    left.metric("Kosten dieser Sitzung", f"{cost:.4f} $")
    right.metric("Tokens", f"{tokens:,}".replace(",", "."))
