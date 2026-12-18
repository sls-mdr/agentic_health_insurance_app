from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse

from domain import DocumentSummary
from orchestrator_api.deps import get_chat_service
from orchestrator_api.routes.chat import _guard_error, client_ip
from orchestrator_api.service import (
    ChatService,
    ForeignProfile,
    NotFound,
    RateLimited,
    UploadRejected,
)
from security.input_validation import MAX_UPLOAD_BYTES

router = APIRouter()


@router.get("/sessions/{session_id}/documents", response_model=list[DocumentSummary])
async def list_documents(session_id: str, service: ChatService = Depends(get_chat_service)):
    try:
        return await service.list_documents(session_id)
    except NotFound:
        raise HTTPException(404, "session not found") from None


@router.post("/documents", response_model=DocumentSummary)
async def upload_document(request: Request, session_id: str = Form(...),
                          insured_person_id: str = Form(...), file: UploadFile = File(...),
                          service: ChatService = Depends(get_chat_service)):
    data = await file.read(MAX_UPLOAD_BYTES + 1)  # one byte more detects "too large"
    try:
        return await service.upload_document(session_id, insured_person_id,
                                             file.filename or "upload",
                                             file.content_type or "", data,
                                             client_ip(request))
    except (NotFound, ForeignProfile, RateLimited) as exc:
        raise _guard_error(exc) from None
    except UploadRejected as exc:
        return JSONResponse({"code": exc.code}, status_code=exc.status)
