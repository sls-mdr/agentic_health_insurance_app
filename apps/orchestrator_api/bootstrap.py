"""Production wiring: Postgres (incl. event outbox), checkpointer, OpenRouter gateway.

The API never talks to Kafka: events go to audit_outbox, the outbox-worker publishes them.
"""

from collections import deque
from contextlib import AsyncExitStack

import httpx
import structlog
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from sqlalchemy import text

from agent_graphs.main_graph import build_main_graph
from agent_graphs.runtime import GraphDeps
from agent_graphs.tools import build_tool_registry
from app_settings import get_settings
from appointments.travel import (
    CachedTravel,
    OsrmClient,
    TransitousClient,
    TravelPlanner,
    make_http_client,
)
from data_access import OutboxEventPublisher, make_engine, make_session_factory
from model_gateway import ModelGateway, ModelRegistry, openrouter_chat_factory
from model_gateway.embeddings import make_embeddings
from model_gateway.probe import probe_private_route
from observability.logging import configure_logging, register_secret
from observability.tracing import configure_tracing
from orchestrator_api.service import ChatService
from orchestrator_api.state import AppState
from rag.store import KnowledgeStore

logger = structlog.get_logger(__name__)


async def build_production_state(app) -> AppState:
    settings = get_settings()
    configure_logging("INFO")
    register_secret(settings.openrouter_api_key.get_secret_value())
    if settings.langsmith_api_key and settings.langsmith_api_key.get_secret_value():
        register_secret(settings.langsmith_api_key.get_secret_value())
    configure_tracing(settings)
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    publisher = OutboxEventPublisher(session_factory)
    registry = ModelRegistry(settings)
    factory = openrouter_chat_factory(settings)
    private_route = await probe_private_route(registry, factory)
    capture = deque(maxlen=200) if (settings.capture_cloud_prompts
                                    and settings.app_profile == "local") else None
    gateway = ModelGateway(registry, factory, capture=capture)
    import chromadb

    store = KnowledgeStore(chromadb.HttpClient(host=settings.chroma_host,
                                               port=settings.chroma_port),
                           make_embeddings(settings))
    stack = AsyncExitStack()
    stack.push_async_callback(engine.dispose)
    travel_http = make_http_client()
    stack.push_async_callback(travel_http.aclose)
    travel = TravelPlanner(CachedTravel(TransitousClient(travel_http)),
                           CachedTravel(OsrmClient(travel_http)))
    deps = GraphDeps(gateway=gateway, tools=build_tool_registry(), publisher=publisher,
                     session_factory=session_factory, store=store, settings=settings,
                     travel=travel)
    checkpointer = await stack.enter_async_context(
        AsyncPostgresSaver.from_conn_string(settings.checkpoint_db_url))
    graph = build_main_graph(deps, checkpointer)
    state = AppState(chat_service=ChatService(graph, deps, session_factory), stack=stack,
                     cloud_prompts=capture)
    logger.info("private_route_mode", mode=settings.private_route_mode, probe=private_route)

    async def readiness() -> dict[str, bool]:
        result = {"postgres": False, "chroma": False,
                  "private_route": private_route != "unavailable"}
        try:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            result["postgres"] = True
        except Exception:
            pass
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                r = await client.get(
                    f"http://{settings.chroma_host}:{settings.chroma_port}/api/v2/heartbeat")
                result["chroma"] = r.status_code == 200
        except httpx.HTTPError:
            pass
        return result

    state.readiness = readiness
    return state
