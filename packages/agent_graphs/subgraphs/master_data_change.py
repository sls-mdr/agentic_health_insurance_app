"""Master-data change (use case 7, Story 7).

The model only extracts what the person wrote. Reading, checking and the confirmation are
fixed steps: get_insured_profile → validate_master_data_change → confirmation →
update_master_data (in execute_confirmed)."""

import structlog
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from pydantic import BaseModel

from agent_graphs.guard import guard_node
from agent_graphs.nodes.begin_turn import last_user_text
from agent_graphs.prompts import MASTER_DATA_EXTRACT, wrap_user
from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from agent_graphs.tool_agent import pending_for, tool_context
from domain import UseCase
from domain.master_data import (
    SCHEMAS,
    ChangeCheck,
    MasterDataField,
    comparison_rows,
    field_label,
)
from domain.texts import t
from model_gateway import GatewayError
from model_gateway.policy import role_for

logger = structlog.get_logger(__name__)


class MasterDataExtraction(BaseModel):
    field: MasterDataField | None = None
    street: str | None = None
    postal_code: str | None = None
    city: str | None = None
    value: str | None = None
    for_other_person: bool = False
    cancel: bool = False


def mark_private(state: MainState) -> list[str]:
    """IDs of messages that must never reach a cloud model, including the last one."""
    ids = list(state.get("private_message_ids") or [])
    last = next((m.id for m in reversed(state.get("messages", []))
                 if isinstance(m, HumanMessage)), None)
    return [*ids, last] if last and last not in ids else ids


def merge_draft(draft: dict, found: MasterDataExtraction) -> dict:
    """Add what the person just wrote. A different field starts a new draft."""
    field = found.field
    if field is None and (found.street or found.postal_code or found.city):
        field = MasterDataField.ADDRESS
    if field is None and draft:
        field = MasterDataField(draft["field"])
    if field is None:
        return {}
    old = draft.get("proposed", {}) if draft.get("field") == field.value else {}
    new = {k: v for k in SCHEMAS[field].model_fields if (v := getattr(found, k))}
    return {"field": field.value, "proposed": {**old, **new}}


async def _extract(state: MainState, turn: TurnContext, draft: dict) -> MasterDataExtraction:
    """Only the last message and the open draft, so old values cannot slip back in."""
    return await turn.gateway.structured(
        role_for(UseCase.MASTER_DATA_CHANGE, "extract"), MasterDataExtraction,
        [SystemMessage(MASTER_DATA_EXTRACT),
         HumanMessage(f"Offene Änderung: {draft or 'keine'}\n"
                      f"{wrap_user(last_user_text(state))}")],
        purpose="extract", usage=turn.usage)


async def master_data_collect(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    # every way out keeps the privacy mark; the draft is dropped unless stated otherwise
    base: dict = {"active_use_case": UseCase.MASTER_DATA_CHANGE.value,
                  "private_message_ids": mark_private(state),
                  "master_data": {}, "awaiting_input": False}
    try:
        found = await _extract(state, turn, dict(state.get("master_data") or {}))
    except GatewayError as exc:
        logger.warning("model_call_failed", node="master_data_collect", code=exc.code)
        return {**base, "answer": t("errors.model_unavailable"),
                "master_data": state.get("master_data") or {},
                "awaiting_input": bool(state.get("awaiting_input"))}
    if found.for_other_person:
        return {**base, "answer": t("master_data.other_person")}
    if found.cancel:
        return {**base, "answer": t("confirm.rejected")}

    draft = merge_draft(dict(state.get("master_data") or {}), found)
    ctx = tool_context(turn, state)
    stored = await turn.deps.tools.execute("get_insured_profile", {}, ctx)
    results = [stored.model_dump(mode="json")]
    if stored.status != "success":
        return {**base, "answer": t("errors.tool_failed"), "tool_results": results}
    if not draft:
        return {**base, "answer": t("master_data.ask_field"), "tool_results": results,
                "awaiting_input": True}
    checked = await turn.deps.tools.execute("validate_master_data_change", draft, ctx)
    results.append(checked.model_dump(mode="json"))
    base["tool_results"] = results
    if checked.status != "success":
        return {**base, "answer": t("errors.tool_failed")}

    check = ChangeCheck.model_validate(checked.facts)
    if check.status == "incomplete":
        missing = ", ".join(t(f"master_data.missing.{part}") for part in check.missing)
        return {**base, "answer": t("master_data.ask_missing", missing=missing),
                "master_data": draft, "awaiting_input": True}
    if check.status != "valid":
        return {**base, "answer": t(f"master_data.code.{check.code}")}
    pending = pending_for(turn, "update_master_data", {
        "field": check.field.value, "proposed": check.after, "expected": check.before})
    pending.summary = t("master_data.confirm", field=field_label(check.field))
    pending.data = {"comparison": comparison_rows(check.field, check.before, check.after),
                    "effect": t(f"master_data.effect.{check.field.value}")}
    return {**base, "pending": pending.model_dump()}


def build_master_data_subgraph():
    g = StateGraph(MainState, context_schema=TurnContext)
    g.add_node("master_data_collect", guard_node(master_data_collect))
    g.add_edge(START, "master_data_collect")
    g.add_edge("master_data_collect", END)
    return g.compile()
