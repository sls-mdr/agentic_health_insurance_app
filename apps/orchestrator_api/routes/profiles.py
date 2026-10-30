from fastapi import APIRouter, Depends

from domain import ProfileSummary
from orchestrator_api.deps import get_chat_service
from orchestrator_api.service import ChatService

router = APIRouter()


@router.get("/profiles", response_model=list[ProfileSummary])
async def list_profiles(service: ChatService = Depends(get_chat_service)):
    return await service.list_profiles()
