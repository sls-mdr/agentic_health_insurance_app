from langchain_core.messages import HumanMessage, SystemMessage

from agent_graphs.prompts import NOTICE_EXTRACT
from data_access import DocumentRepository
from domain import UseCase
from domain.documents import MIN_TEXT_CHARS
from domain.notice import NoticeContent
from model_gateway import GatewayError
from model_gateway.policy import role_for
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.notice import ExtractNoticeInput


async def extract_notice_content_impl(args: ExtractNoticeInput,
                                      ctx: ToolCallContext) -> NoticeContent:
    async with ctx.session_factory() as s:
        doc = await DocumentRepository(s).get(ctx.insured_person_id, args.document_id)
    if doc is None:
        raise ToolError("not_found")  # also for documents of other persons
    if len(doc.content_text.strip()) < MIN_TEXT_CHARS:
        raise ToolError("unreadable")
    gateway, usage = ctx.extras["gateway"], ctx.extras["usage"]
    try:
        return await gateway.structured(
            role_for(UseCase.NOTICE_OBJECTION, "extract"), NoticeContent,
            [SystemMessage(NOTICE_EXTRACT),
             HumanMessage(f"<document>\n{doc.content_text}\n</document>")],
            purpose="extract", usage=usage)
    except GatewayError as exc:
        raise ToolError("model_unavailable") from exc
