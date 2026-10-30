import streamlit as st

from orchestrator_api.contracts import GraphStep


def step_line(step: GraphStep) -> str:
    duration = f" ({step.duration_ms} ms)" if step.duration_ms is not None else ""
    return f"✓ {step.label}{duration}"


def render_steps(steps: list[GraphStep]) -> None:
    for step in steps:
        st.write(step_line(step))
