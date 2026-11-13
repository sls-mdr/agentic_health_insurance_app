import time
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from uuid import uuid4

import structlog
from fastapi import FastAPI, Request

from orchestrator_api.routes import chat, debug, documents, health, profiles, sessions
from orchestrator_api.state import AppState

logger = structlog.get_logger("orchestrator_api.http")

StateBuilder = Callable[[FastAPI], Awaitable[AppState]]


def create_app(state_builder: StateBuilder | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        builder = state_builder
        if builder is None:
            from orchestrator_api.bootstrap import build_production_state

            builder = build_production_state
        app.state.app_state = await builder(app)
        try:
            yield
        finally:
            await app.state.app_state.close()

    app = FastAPI(title="KK Orchestrator API", lifespan=lifespan)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        request_id = uuid4().hex[:12]
        structlog.contextvars.bind_contextvars(request_id=request_id)
        started = time.monotonic()
        try:
            response = await call_next(request)
        finally:
            structlog.contextvars.unbind_contextvars("request_id")
        logger.info("http_request", request_id=request_id, method=request.method,
                    path=request.url.path, status=response.status_code,
                    duration_ms=int((time.monotonic() - started) * 1000))
        response.headers["x-request-id"] = request_id
        return response
    for module in (health, profiles, sessions, chat, documents, debug):
        app.include_router(module.router)
    return app


app = create_app()
