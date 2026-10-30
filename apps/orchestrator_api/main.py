from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from orchestrator_api.routes import chat, health, profiles, sessions
from orchestrator_api.state import AppState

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
    for module in (health, profiles, sessions, chat):
        app.include_router(module.router)
    return app


app = create_app()
