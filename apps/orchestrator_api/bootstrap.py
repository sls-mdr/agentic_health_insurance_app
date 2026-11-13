"""Production wiring: Postgres, Kafka, checkpointer, OpenRouter gateway."""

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
from data_access import make_engine, make_session_factory
from event_contracts import KafkaEventPublisher
from model_gateway import ModelGateway, ModelRegistry, openrouter_chat_factory
from model_gateway.embeddings import make_embeddings
from model_gateway.probe import probe_private_route
from observability.logging import configure_logging, register_secret
from orchestrator_api.service import ChatService
from orchestrator_api.state import AppState
from rag.store import KnowledgeStore

logger = structlog.get_logger(__name__)


async def build_production_state(app) -> AppState:
    settings = get_settings()
    configure_logging("INFO")
    register_secret(settings.openrouter_api_key.get_secret_value())
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    publisher = KafkaEventPublisher(settings.kafka_bootstrap)
    kafka_ok = {"started": False}
    try:
        await publisher.start()
        kafka_ok["started"] = True
    except Exception as exc:  # read-only answers keep working without Kafka
        logger.warning("kafka_start_failed", error=str(exc))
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
    deps = GraphDeps(gateway=gateway, tools=build_tool_registry(), publisher=publisher,
                     session_factory=session_factory, store=store, settings=settings)
    stack = AsyncExitStack()
    stack.push_async_callback(engine.dispose)
    stack.push_async_callback(publisher.stop)
    checkpointer = await stack.enter_async_context(
        AsyncPostgresSaver.from_conn_string(settings.checkpoint_db_url))
    graph = build_main_graph(deps, checkpointer)
    state = AppState(chat_service=ChatService(graph, deps, session_factory), stack=stack,
                     cloud_prompts=capture)
    logger.info("private_route_mode", mode=settings.private_route_mode, probe=private_route)

    async def readiness() -> dict[str, bool]:
        result = {"postgres": False, "chroma": False, "kafka": kafka_ok["started"],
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
