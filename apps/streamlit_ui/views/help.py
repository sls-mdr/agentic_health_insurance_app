import streamlit as st
from pydantic import BaseModel

from domain.texts import t

USE_CASES = ("benefit_history", "notice_objection", "care_guidance", "master_data_change")


class HelpEntry(BaseModel):
    use_case: str
    title: str
    description: str
    examples: list[str]


def help_entries() -> list[HelpEntry]:
    return [HelpEntry(use_case=uc, title=t(f"help.{uc}.title"),
                      description=t(f"help.{uc}.description"),
                      examples=[t(f"help.examples.{uc}.{i}") for i in (1, 2, 3)])
            for uc in USE_CASES]


def _queue(message: str) -> None:
    st.session_state["queued_message"] = message


def render_help() -> None:
    with st.sidebar.expander("Hilfe"):
        for entry in help_entries():
            st.markdown(f"**{entry.title}**  \n{entry.description}")
            for i, example in enumerate(entry.examples):
                st.button(example, key=f"help-{entry.use_case}-{i}", on_click=_queue,
                          args=(example,), use_container_width=True)
        st.markdown(f"**{t('help.later.title')}**  \n{t('help.later.items')}")
