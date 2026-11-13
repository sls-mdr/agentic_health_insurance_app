from fastapi import Request

from orchestrator_api.service import ChatService
from orchestrator_api.state import AppState


def get_state(request: Request) -> AppState:
    return request.app.state.app_state


def get_chat_service(request: Request) -> ChatService:
    return get_state(request).chat_service
