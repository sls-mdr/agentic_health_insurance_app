from uuid import uuid4

from langchain_core.messages import HumanMessage, SystemMessage

from agent_graphs.prompts import NOTICE_EXTRACT
from data_access import CaseRepository, DocumentRepository
from data_access.models import Case, Document
from domain import UseCase
from domain.deadlines import DeadlineInput, DeadlineResult, calculate_deadline
from domain.documents import MIN_TEXT_CHARS
from domain.notice import NoticeContent
from event_contracts import EventPublishError, emit
from model_gateway import GatewayError
from model_gateway.policy import role_for
from rag.models import Source
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.knowledge import SearchKnowledgeInput, SearchKnowledgeOutput
from tool_contracts.notice import CreateObjectionInput, ExtractNoticeInput, SavedObjection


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


async def calculate_deadline_impl(args: DeadlineInput, ctx: ToolCallContext) -> DeadlineResult:
    result = calculate_deadline(args)
    await emit(ctx.events, ctx.publisher, "deadline.calculated",
               {"status": result.status, "rule": result.rule, "reason": result.reason},
               actor_type="tool", data_classification="internal", tool_name="calculate_deadline")
    return result


async def search_legal_knowledge_impl(args: SearchKnowledgeInput,
                                      ctx: ToolCallContext) -> SearchKnowledgeOutput:
    store = ctx.extras.get("store")
    if store is None:
        raise ToolError("store_unavailable")
    hits = await store.query("legal_knowledge", args.query, 4, where={"lang": "de"})
    return SearchKnowledgeOutput(sources=[
        Source(number=i, title=h.metadata.title, url=h.metadata.url, excerpt=h.text[:300],
               score=h.score, as_of=h.metadata.as_of, collection=h.metadata.collection,
               section=h.metadata.section) for i, h in enumerate(hits, start=1)])


async def create_objection_draft_impl(args: CreateObjectionInput,
                                      ctx: ToolCallContext) -> SavedObjection:
    """One transaction: idempotency check, document + case, audit event, commit.
    The audit event is published before the commit; without it the save rolls back."""
    key = ctx.idempotency_key or uuid4().hex
    async with ctx.session_factory() as s:
        async with s.begin():
            documents = DocumentRepository(s)
            existing = await documents.find_by_key(key)
            if existing is not None:
                case = await CaseRepository(s).for_document(existing.id)
                return SavedObjection(document_id=existing.id,
                                      case_id=case.id if case else "", status="already_saved")
            if await documents.get(ctx.insured_person_id, args.notice_document_id) is None:
                raise ToolError("not_found")
            doc_id = f"OD-{uuid4().hex[:10]}"
            await documents.add(Document(
                id=doc_id, person_id=ctx.insured_person_id, kind="objection_draft",
                title=args.draft.title, content_text=args.draft.body_markdown,
                source="generated", idempotency_key=key,
                metadata_={"notice_document_id": args.notice_document_id,
                           "reasons": len(args.draft.reasons)}))
            case_id = f"CASE-{uuid4().hex[:10]}"
            await CaseRepository(s).add(Case(id=case_id, person_id=ctx.insured_person_id,
                                             kind="objection", status="draft",
                                             document_id=doc_id, idempotency_key=key))
            try:
                await emit(ctx.events, ctx.publisher, "document.saved",
                           {"document_id": doc_id, "case_id": case_id,
                            "kind": "objection_draft"},
                           actor_type="tool", data_classification="internal", required=True,
                           tool_name="create_objection_draft", idempotency_key=key,
                           confirmation_reference=ctx.idempotency_key)
            except EventPublishError as exc:
                raise ToolError("audit_unavailable") from exc
    return SavedObjection(document_id=doc_id, case_id=case_id, status="saved")
