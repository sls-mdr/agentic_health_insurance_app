from rag.models import Source
from tool_contracts import ToolCallContext, ToolError
from tool_contracts.knowledge import SearchKnowledgeInput, SearchKnowledgeOutput


async def search_health_info_impl(args: SearchKnowledgeInput,
                                  ctx: ToolCallContext) -> SearchKnowledgeOutput:
    """Phase 1: care_knowledge only (design 6.4); health_knowledge follows in Phase 3."""
    store = ctx.extras.get("store")
    if store is None:
        raise ToolError("store_unavailable")
    hits = await store.query("care_knowledge", args.query, 4, where={"lang": "de"})
    return SearchKnowledgeOutput(sources=[
        Source(number=i, title=h.metadata.title, url=h.metadata.url, excerpt=h.text[:300],
               score=h.score, as_of=h.metadata.as_of, collection=h.metadata.collection,
               section=h.metadata.section) for i, h in enumerate(hits, start=1)])
