"""Confirmation flow (Spec 2.3). LangGraph re-runs a node from its start on resume,
so the request event is emitted in prepare_confirmation and only await_confirmation
calls interrupt()."""

from langgraph.runtime import Runtime
from langgraph.types import interrupt

from agent_graphs.runtime import TurnContext
from agent_graphs.state import MainState
from agent_graphs.tool_agent import PendingAction, tool_context
from domain.master_data import MasterDataField, field_label
from domain.texts import t


async def prepare_confirmation(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    pending = PendingAction.model_validate(state["pending"])
    event = await runtime.context.emit(
        "action.confirmation.requested",
        # never the summary: it is free text for the person and may contain personal data
        {"kind": pending.kind, "tool_name": pending.tool_name},
        actor_type="agent", data_classification="internal",
        confirmation_reference=pending.confirmation_id, tool_name=pending.tool_name)
    pending.requested_event_id = event.event_id
    return {"pending": pending.model_dump(),
            "answer": f"{t('confirm.question')} {pending.summary}"}


async def await_confirmation(state: MainState) -> dict:
    value = interrupt(state["pending"])
    return {"decision": value}


async def execute_confirmed(state: MainState, runtime: Runtime[TurnContext]) -> dict:
    turn = runtime.context
    pending = PendingAction.model_validate(state["pending"])
    decision = state.get("decision") or {}
    if turn.events.last_event_id is None:
        turn.events.last_event_id = pending.requested_event_id
    done = {"pending": None, "decision": None}
    common = {"actor_type": "customer", "data_classification": "internal",
              "confirmation_reference": pending.confirmation_id, "tool_name": pending.tool_name}

    if decision.get("confirmation_id") != pending.confirmation_id:
        await turn.emit("action.confirmation.rejected", {"reason": "stale"}, **common)
        return {**done, "answer": t("confirm.stale")}
    if decision.get("decision") != "approve":
        await turn.emit("action.confirmation.rejected", {"reason": "customer"}, **common)
        return {**done, "answer": t(pending.data.get("on_reject") or "confirm.rejected")}

    await turn.emit("action.confirmation.granted", {"kind": pending.kind}, **common)
    if pending.kind == "data_review":
        corrections = decision.get("corrections") or {}
        return {**done, "decision": {"approved": True, "corrections": corrections,
                                     "data": pending.data,
                                     "return_to": pending.data.get("return_to")}}
    ctx = tool_context(turn, state, idempotency_key=pending.confirmation_id)
    result = await turn.deps.tools.execute(pending.tool_name or "", pending.args, ctx)
    answer = result_text(result)
    if pending.data.get("return_to"):
        done["decision"] = {"return_to": pending.data["return_to"]}
    return {**done, "answer": answer,
            "tool_results": [*(state.get("tool_results") or []), result.model_dump(mode="json")]}


_SUCCESS_TEXT = {
    "create_objection_draft": lambda facts: t("notice.saved"),
    "request_callback": lambda facts: t("care.callback_done",
                                        name=facts.get("contact_point_name", "")),
    "update_master_data": lambda facts: t("master_data.changed",
                                          field=field_label(MasterDataField(facts["field"]))),
}


def result_text(result) -> str:
    """Tool-specific success text; a failed write never claims success."""
    if result.status == "success":
        make = _SUCCESS_TEXT.get(result.tool_name)
        return make(result.facts) if make else t("confirm.done")
    if result.error_code in ("audit_unavailable", "write_failed"):
        return t("errors.write_failed")
    if result.error_code == "stale_value":
        return t("master_data.stale")
    return t("errors.tool_failed")


def after_execute(state: MainState) -> str:
    """Data reviews return to their owning flow (M4); actions end the turn."""
    return (state.get("decision") or {}).get("return_to") or "finalize"
