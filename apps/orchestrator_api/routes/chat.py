import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse

from domain.texts import t
from orchestrator_api.contracts import ChatRequest, ConfirmRequest
from orchestrator_api.deps import get_chat_service
from orchestrator_api.service import (
    ChatService,
    ConfirmationNotPending,
    ForeignProfile,
    NotFound,
    RateLimited,
)

router = APIRouter()


def client_ip(request: Request) -> str | None:
    """The direct peer. X-Forwarded-For is ignored on purpose: the API port is reachable
    directly, so a client could set any value there and get a fresh bucket each time."""
    return request.client.host if request.client else None


async def _ndjson(lines: AsyncIterator[dict]) -> AsyncIterator[bytes]:
    async for line in lines:
        yield (json.dumps(line, ensure_ascii=False) + "\n").encode()


def _guard_error(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFound):
        return HTTPException(404, "session not found")
    if isinstance(exc, ForeignProfile):
        return HTTPException(403, {"code": "foreign_profile"})
    return HTTPException(429, {"code": "rate_limited", "message": t("errors.rate_limited")})


@router.post("/chat")
async def chat(req: ChatRequest, request: Request,
               service: ChatService = Depends(get_chat_service)):
    try:
        await service.authorize(req.session_id, req.insured_person_id, client_ip(request))
    except (NotFound, ForeignProfile, RateLimited) as exc:
        raise _guard_error(exc) from None
    return StreamingResponse(_ndjson(service.stream_message(req)),
                             media_type="application/x-ndjson")


@router.post("/chat/confirm")
async def confirm(req: ConfirmRequest, request: Request,
                  service: ChatService = Depends(get_chat_service)):
    try:
        stream = await service.start_confirmation(req, client_ip(request))
    except (NotFound, ForeignProfile, RateLimited) as exc:
        raise _guard_error(exc) from None
    except ConfirmationNotPending:
        raise HTTPException(409, {"code": "not_pending"}) from None
    return StreamingResponse(_ndjson(stream), media_type="application/x-ndjson")
