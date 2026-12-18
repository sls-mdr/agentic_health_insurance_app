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


@pytest.fixture
def client_with_echo(settings_stub, monkeypatch):
    from tests.support.echo_tool import echo_script, install_echo

    holder: dict = {}

    async def build(app) -> AppState:
        env = await GraphEnv.create(settings_stub)
        install_echo(env, monkeypatch)
        env.script(ModelRole.PRIVATE_DATA, echo_script())
        holder["env"] = env
        return AppState.from_graph_env(env, today=lambda: TODAY)

    with TestClient(create_app(state_builder=build)) as c:
        c.graph_env = holder["env"]
        yield c


def chat_req(session_id: str, message: str, person: str = "P001", **kw) -> dict:
    return {"session_id": session_id, "insured_person_id": person, "message": message, **kw}


def last_final(response) -> dict:
    lines = ndjson(response)
    assert lines[-1]["type"] == "final", lines[-1]
    return lines[-1]


@pytest.fixture
def publisher(client):
    return client.graph_env.publisher


@pytest.fixture
def client_low_limit(settings_stub):
    low = settings_stub.model_copy(update={"rate_limit_capacity": 2,
                                           "rate_limit_refill_per_s": 0.0})

    async def build(app) -> AppState:
        env = await GraphEnv.create(low)
        env.script(ModelRole.PRIVATE_DATA, benefit_script() * 3)
        return AppState.from_graph_env(env, today=lambda: TODAY)

    with TestClient(create_app(state_builder=build)) as c:
        yield c


@pytest.fixture
def client_low_ip_limit(settings_stub):
    low = settings_stub.model_copy(update={"rate_limit_ip_capacity": 5,
                                           "rate_limit_ip_refill_per_s": 0.0})

    async def build(app) -> AppState:
        env = await GraphEnv.create(low)
        env.script(ModelRole.PRIVATE_DATA, benefit_script() * 4)
        return AppState.from_graph_env(env, today=lambda: TODAY)

    with TestClient(create_app(state_builder=build)) as c:
        yield c


@pytest.fixture
def client_rag(settings_stub):
    from tests.fakes import FakeKnowledgeStore
    from tests.support.graph_env import script_care_rag

    async def build(app) -> AppState:
        env = await GraphEnv.create(settings_stub)
        env.deps.store = FakeKnowledgeStore()
        env.route_to(Intent.CARE_GUIDANCE)
        script_care_rag(env)
        return AppState.from_graph_env(env, today=lambda: TODAY)

    with TestClient(create_app(state_builder=build)) as c:
        yield c


@pytest.fixture
def session_p005(client_rag) -> str:
    return client_rag.post("/sessions", json={"insured_person_id": "P005"}).json()["session_id"]


NOTICE_TXT = (
    "FIKTIVER BESCHEID – nur für Schulungszwecke\n"
    "Absender: Musterkasse Gesundheit (fiktiv)\nBescheiddatum: 01.10.2026\n"
    "Betreff: Ihr Antrag auf Kostenübernahme für Einlagen\n"
    "Wir lehnen die Kostenübernahme ab, weil die Verordnung fehlt.\n"
    "Rechtsbehelfsbelehrung: Gegen diesen Bescheid können Sie innerhalb eines Monats nach "
    "Bekanntgabe Widerspruch erheben.\n")


@pytest.fixture
def session_p003(client) -> str:
    return client.post("/sessions", json={"insured_person_id": "P003"}).json()["session_id"]
