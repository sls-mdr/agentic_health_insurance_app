import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from orchestrator_api.contracts import ChatRequest
from orchestrator_api.deps import get_chat_service
from orchestrator_api.service import ChatService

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
