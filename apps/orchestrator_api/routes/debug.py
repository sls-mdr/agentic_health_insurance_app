from fastapi import APIRouter, Depends, HTTPException

from orchestrator_api.deps import get_state
from orchestrator_api.state import AppState

router = APIRouter()


@router.get("/debug/cloud-prompts")
async def cloud_prompts(state: AppState = Depends(get_state)) -> list[dict]:
    """Test-only: texts sent to cloud model roles. 404 unless explicitly enabled
    (CAPTURE_CLOUD_PROMPTS=true and APP_PROFILE=local)."""
    if state.cloud_prompts is None:
        raise HTTPException(404)
    return list(state.cloud_prompts)
