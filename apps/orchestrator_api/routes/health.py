from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from orchestrator_api.deps import get_state
from orchestrator_api.state import AppState

router = APIRouter(prefix="/health")


@router.get("/live")
async def live() -> dict:
    return {"status": "ok"}


@router.get("/ready")
async def ready(state: AppState = Depends(get_state)) -> JSONResponse:
    checks = await state.readiness()
    return JSONResponse({"ready": all(checks.values()), "checks": checks},
                        status_code=200 if all(checks.values()) else 503)
