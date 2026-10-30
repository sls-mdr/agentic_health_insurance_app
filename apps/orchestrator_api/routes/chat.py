import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from orchestrator_api.contracts import ChatRequest, ConfirmRequest
from orchestrator_api.deps import get_chat_service
from orchestrator_api.service import ChatService, ConfirmationNotPending, NotFound

router = APIRouter()


async def _ndjson(lines: AsyncIterator[dict]) -> AsyncIterator[bytes]:
    async for line in lines:
        yield (json.dumps(line, ensure_ascii=False) + "\n").encode()


@router.post("/chat")
async def chat(req: ChatRequest, service: ChatService = Depends(get_chat_service)):
    if await service.get_session(req.session_id) is None:
        raise HTTPException(404, "session not found")
    return StreamingResponse(_ndjson(service.stream_message(req)),
                             media_type="application/x-ndjson")


@router.post("/chat/confirm")
async def confirm(req: ConfirmRequest, service: ChatService = Depends(get_chat_service)):
    try:
        stream = await service.start_confirmation(req)
    except NotFound:
        raise HTTPException(404, "session not found") from None
    except ConfirmationNotPending:
        raise HTTPException(409, {"code": "not_pending"}) from None
    return StreamingResponse(_ndjson(stream), media_type="application/x-ndjson")
