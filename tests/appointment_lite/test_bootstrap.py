import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import SecretStr

from appointment_lite.bootstrap import lite_runtime
from appointment_lite.graph import build_lite_graph, thread_id
from appointment_lite.llm import MODELS, make_chat
from appointment_lite.settings import LiteSettings
from appointments.tools import TOOL_DEFS

from .fake_chat import FakeChat, call

pytestmark = pytest.mark.graph


def _settings(tmp_path, **kw) -> LiteSettings:
    return LiteSettings(_env_file=None, db_path=str(tmp_path / "sub" / "app.db"), **kw)


def test_settings_defaults(tmp_path, monkeypatch):
    for name in ("OPENROUTER_API_KEY", "DB_PATH", "DEFAULT_MODEL", "LANGSMITH_TRACING"):
        monkeypatch.delenv(name, raising=False)
    s = LiteSettings(_env_file=None)
    assert s.openrouter_base_url == "https://openrouter.ai/api/v1"
    assert s.db_path == "data/app.db"
    assert s.default_model == "openai/gpt-4.1-mini"
    assert s.langsmith_tracing is False
    assert s.langsmith_endpoint == "https://eu.api.smith.langchain.com"


def test_models_cover_three_vendors():
    vendors = {m.split("/")[0] for m in MODELS}
    assert {"openai", "google", "anthropic"} <= vendors
    assert "openai/gpt-4.1-mini" in MODELS


def test_make_chat_requests_usage(tmp_path):
    s = _settings(tmp_path, openrouter_api_key=SecretStr("sk-or-test"))
    chat = make_chat("openai/gpt-4.1-mini", 0.2, 500, s)
    assert chat.model_name == "openai/gpt-4.1-mini"
    assert chat.temperature == 0.2 and chat.max_tokens == 500
    assert chat.extra_body == {"usage": {"include": True}}
    assert chat.openai_api_base == "https://openrouter.ai/api/v1"


async def test_bootstrap_creates_and_seeds_once(tmp_path):
    s = _settings(tmp_path)
    async with lite_runtime(s) as rt:
        assert isinstance(rt.checkpointer, AsyncSqliteSaver)
        persons = await rt.persons.list_demo()
        assert {p.id for p in persons} >= {"P101", "P102", "P103"}
    # second start: no second seed (would fail on duplicate keys), data still there
    async with lite_runtime(s) as rt:
        profile = await rt.service_factory().profile_context("P102")
        assert profile["starts"] == ["home"]
        # the graph runs on the SQLite checkpointer
        chat = FakeChat([call("get_profile_context"), AIMessage("Fertig.")])
        g = build_lite_graph(rt.service_factory, chat, {d.name for d in TOOL_DEFS}, rt.checkpointer)
        cfg = {"configurable": {"thread_id": thread_id("P102", "s1")}}
        await g.ainvoke(
            {"messages": [HumanMessage("Was weißt du über mich?")], "person_id": "P102"}, cfg
        )
    async with lite_runtime(s) as rt:
        g = build_lite_graph(rt.service_factory, FakeChat([]), set(), rt.checkpointer)
        state = await g.aget_state(cfg)
        assert state.values["messages"][-1].content == "Fertig."
