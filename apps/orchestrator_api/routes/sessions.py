from fastapi import APIRouter, Depends, HTTPException

from orchestrator_api.contracts import SessionCreate, SessionInfo
from orchestrator_api.deps import get_chat_service
from orchestrator_api.service import ChatService, NotFound

router = APIRouter()


@router.post("/sessions", response_model=SessionInfo)
async def create_session(body: SessionCreate,
                         service: ChatService = Depends(get_chat_service)) -> SessionInfo:
    try:
        return await service.create_session(body.insured_person_id)
    except NotFound:
        raise HTTPException(404, "profile not found") from None
