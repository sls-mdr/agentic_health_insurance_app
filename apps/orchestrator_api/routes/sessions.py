from fastapi import APIRouter, Depends, HTTPException, Request

from domain.texts import t
from orchestrator_api.contracts import SessionCreate, SessionInfo
from orchestrator_api.deps import get_chat_service
from orchestrator_api.routes.chat import client_ip
from orchestrator_api.service import ChatService, NotFound, RateLimited

router = APIRouter()


@router.post("/sessions", response_model=SessionInfo)
async def create_session(body: SessionCreate, request: Request,
                         service: ChatService = Depends(get_chat_service)) -> SessionInfo:
    try:
        return await service.create_session(body.insured_person_id, client_ip(request))
    except NotFound:
        raise HTTPException(404, "profile not found") from None
    except RateLimited:
        raise HTTPException(429, {"code": "rate_limited",
                                  "message": t("errors.rate_limited")}) from None
