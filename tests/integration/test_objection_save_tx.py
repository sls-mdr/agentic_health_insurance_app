import pytest

from agent_graphs.tools.notice import create_objection_draft_impl
from domain.notice import ObjectionDraft
from tool_contracts import ToolError
from tool_contracts.notice import CreateObjectionInput

pytestmark = pytest.mark.integration

DRAFT = ObjectionDraft(title="Widerspruch gegen den Bescheid vom 12.10.2026",
                       body_markdown="FIKTIVER ENTWURF", reasons=["Grund"], source_refs=[])


async def test_save_is_atomic_and_idempotent(tool_ctx_db_p003):
    tool_ctx_db_p003.idempotency_key = "save-1"
    args = CreateObjectionInput(draft=DRAFT, notice_document_id="D-P003-1")
    a = await create_objection_draft_impl(args, tool_ctx_db_p003)
    b = await create_objection_draft_impl(args, tool_ctx_db_p003)
    assert a.status == "saved" and b.status == "already_saved"
    assert a.document_id == b.document_id and a.case_id == b.case_id
    assert await tool_ctx_db_p003.count_saved("save-1") == (1, 1)
    assert [e.event_type for e in tool_ctx_db_p003.publisher.events] == [
        "document.saved", "tool.execution.replayed"]


async def test_save_rolls_back_without_audit(tool_ctx_db_p003):
    tool_ctx_db_p003.idempotency_key = "save-2"
    tool_ctx_db_p003.publisher.fail = True
    with pytest.raises(ToolError, match="audit_unavailable"):
        await create_objection_draft_impl(
            CreateObjectionInput(draft=DRAFT, notice_document_id="D-P003-1"), tool_ctx_db_p003)
    assert await tool_ctx_db_p003.count_saved("save-2") == (0, 0)


async def test_other_persons_notice_rejected(tool_ctx_db_p003):
    tool_ctx_db_p003.idempotency_key = "save-2"
    with pytest.raises(ToolError, match="not_found"):
        await create_objection_draft_impl(
            CreateObjectionInput(draft=DRAFT, notice_document_id="D-P004-1"), tool_ctx_db_p003)
