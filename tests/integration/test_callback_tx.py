import asyncio
from dataclasses import replace

import pytest

from agent_graphs.tools.care import request_callback_impl
from event_contracts import EventContext
from tests.integration.conftest import count_callbacks, cp_id_for_async
from tool_contracts import ToolError
from tool_contracts.care import RequestCallbackInput

pytestmark = pytest.mark.integration


async def test_request_callback_is_idempotent(tool_ctx_db):
    tool_ctx_db.idempotency_key = "conf-1"
    cp = await cp_id_for_async("P005")
    a = await request_callback_impl(RequestCallbackInput(contact_point_id=cp,
                                                         topic="Pflegeberatung"), tool_ctx_db)
    b = await request_callback_impl(RequestCallbackInput(contact_point_id=cp,
                                                         topic="Pflegeberatung"), tool_ctx_db)
    assert a.callback_id == b.callback_id and b.status == "already_requested"
    assert a.status == "requested" and await count_callbacks("P005") == 1
    assert [e.event_type for e in tool_ctx_db.publisher.events] == [
        "callback.requested", "tool.execution.replayed"]
    assert "*" in a.phone_masked


async def test_callback_rolls_back_when_audit_fails(tool_ctx_db):
    tool_ctx_db.publisher.fail = True
    tool_ctx_db.idempotency_key = "conf-2"
    cp = await cp_id_for_async("P005")
    with pytest.raises(ToolError, match="audit_unavailable"):
        await request_callback_impl(RequestCallbackInput(contact_point_id=cp, topic="x"),
                                    tool_ctx_db)
    assert await count_callbacks("P005", key="conf-2") == 0


async def test_foreign_region_contact_point_rejected(tool_ctx_db):
    tool_ctx_db.idempotency_key = "conf-3"
    cp = await cp_id_for_async("P005", foreign=True)
    with pytest.raises(ToolError, match="unknown_contact_point"):
        await request_callback_impl(RequestCallbackInput(contact_point_id=cp, topic="x"),
                                    tool_ctx_db)


async def test_parallel_retry_creates_one_callback(tool_ctx_db):
    args = RequestCallbackInput(contact_point_id=await cp_id_for_async("P005"), topic="x")

    def ctx():
        events = EventContext(correlation_id="c", conversation_id="it-care",
                              insured_person_id="P005")
        return replace(tool_ctx_db, idempotency_key="conf-1", events=events)

    results = await asyncio.gather(request_callback_impl(args, ctx()),
                                   request_callback_impl(args, ctx()))
    assert {r.status for r in results} == {"requested", "already_requested"}
    assert await count_callbacks("P005", key="conf-1") == 1
