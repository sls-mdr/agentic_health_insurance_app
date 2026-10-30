import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agent_graphs.nodes.route_intent import RouteDecision
from domain import Intent
from model_gateway import ModelRole
from orchestrator_api.main import create_app
from orchestrator_api.state import AppState
from tests.support.graph_env import TODAY, GraphEnv


def benefit_script() -> list:
    return [
        RouteDecision(intent=Intent.BENEFIT_HISTORY, confidence=0.9),
        AIMessage("", tool_calls=[{"name": "get_benefit_history",
                                   "args": {"start_date": "2025-01-01", "end_date": "2025-12-31"},
                                   "id": "c1"}]),
        AIMessage("2025 hatten Sie mehrere Behandlungen."),
    ]


@pytest.fixture
def client(settings_stub):
    holder: dict = {}

    async def build(app) -> AppState:
        env = await GraphEnv.create(settings_stub)
        env.script(ModelRole.PRIVATE_DATA, benefit_script())
        holder["env"] = env
        return AppState.from_graph_env(env, today=lambda: TODAY)

    app = create_app(state_builder=build)
    with TestClient(app) as c:
        c.graph_env = holder["env"]
        yield c


@pytest.fixture
def session_p001(client) -> str:
    return client.post("/sessions", json={"insured_person_id": "P001"}).json()["session_id"]


def ndjson(response) -> list[dict]:
    return [json.loads(line) for line in response.iter_lines() if line]
