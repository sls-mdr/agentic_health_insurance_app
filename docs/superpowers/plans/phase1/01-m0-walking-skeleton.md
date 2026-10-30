# M0 – Walking Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One real question ("Welche Behandlungen hatte ich 2025?") flows Streamlit → FastAPI (NDJSON) → LangGraph main graph with Postgres checkpointer → `get_benefit_history` → `PRIVATE_DATA` model → answer, with the event chain visible in Kafbat UI.

**Architecture / Tech Stack / Global Constraints / Review Focus / Shared Interfaces:** see `00-overview.md` — binding for every task here.

**Spec:** `docs/superpowers/specs/2026-10-30-phase1-walking-skeleton-design.md` §5 M0.

---

### Task 0.1: Project scaffold and settings

**Files:**
- Create: `pyproject.toml`, `.python-version` (`3.13`), `.gitignore`, `.env.example`, `Makefile`, `packages/app_settings/__init__.py`, `packages/app_settings/settings.py`, `tests/conftest.py`, `tests/unit/test_settings.py`
- Create empty packages (`__init__.py` only): every directory in the overview layout under `packages/` and `apps/`

**Interfaces:**
- Produces: `Settings`, `get_settings()` (overview).

- [ ] **Step 1: Create `pyproject.toml`**
  `name = "kk-app"`, `requires-python = "==3.13.*"`, hatchling with `[tool.hatch.build.targets.wheel] packages = [all 12 package dirs]`. Add ruff (line-length 100, target py313), pytest config: `asyncio_mode = "auto"`, `pythonpath = ["."]`, markers `unit, graph, contract, integration, e2e, eval`, `addopts = "-m 'unit or graph or contract'"`. Add runtime deps with `uv add --bounds exact` (list in overview Tech Stack) and dev deps `uv add --dev --bounds exact pytest pytest-asyncio ruff`.

- [ ] **Step 2: Write the failing test** `tests/unit/test_settings.py`

```python
pytestmark = pytest.mark.unit

def test_settings_read_env_and_hide_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret")
    monkeypatch.setenv("MODEL_PRIVATE_DATA", "a/b"); monkeypatch.setenv("MODEL_CLOUD_STANDARD", "c/d")
    monkeypatch.setenv("MODEL_CLOUD_REASONING", "e/f")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x"); monkeypatch.setenv("CHECKPOINT_DB_URL", "postgresql://x")
    s = Settings(_env_file=None)
    assert s.openrouter_base_url == "https://openrouter.ai/api/v1"
    assert s.embedding_model == "openai/text-embedding-3-small"
    assert "sk-or-secret" not in repr(s) and "sk-or-secret" not in s.model_dump_json()
```

- [ ] **Step 3: Run** `uv run pytest tests/unit/test_settings.py -v` → FAIL (import error).
- [ ] **Step 4: Implement `Settings` / `get_settings()`** exactly as in the overview. `.env.example` lists every field with local defaults (host ports from overview) and `OPENROUTER_API_KEY=` empty.
- [ ] **Step 5: Run** the test → PASS. Run `uv run ruff check .` → no errors.
- [ ] **Step 6: Makefile targets**: `up` (`docker compose -f infra/compose/docker-compose.yml --env-file .env up -d --build --wait`), `down`, `logs`, `test` (`uv run pytest`), `test-int` (`-m integration`), `e2e` (`-m e2e`), `reset-demo` (added in M6), `lint`.
- [ ] **Step 7: Commit** `git commit -m "chore: scaffold uv workspace and settings"`

---

### Task 0.2: Event contracts and publishers

**Files:**
- Create: `packages/event_contracts/{envelope.py,topics.py,context.py,publishers.py,emit.py,__init__.py}`
- Test: `tests/unit/test_event_contracts.py`

**Interfaces:**
- Produces: everything under "event_contracts" in the overview, with the full event catalog in `EVENT_TOPICS`.

- [ ] **Step 1: Write failing tests**

```python
pytestmark = pytest.mark.unit

def test_new_event_chains_causation():
    ctx = EventContext(correlation_id="c1", conversation_id="conv", insured_person_id="P001")
    e1 = ctx.new_event("customer.message.received", {}, actor_type="customer", data_classification="personal")
    e2 = ctx.new_event("intent.benefit_history.detected", {}, actor_type="agent", data_classification="internal")
    assert e1.causation_id is None and e2.causation_id == e1.event_id
    assert e1.correlation_id == e2.correlation_id == "c1" and ctx.last_event_id == e2.event_id

def test_topic_mapping():
    assert topic_for("tool.execution.completed") == Topic.TOOL_EXECUTIONS
    assert topic_for("callback.requested") == Topic.DOMAIN_EVENTS
    assert topic_for("input.validation.failed") == Topic.SECURITY_EVENTS
    with pytest.raises(KeyError): topic_for("made.up")

def test_envelope_json_roundtrip():
    e = EventContext(correlation_id="c", conversation_id="v", insured_person_id=None).new_event(
        "assistant.response.sent", {"chars": 10}, actor_type="agent", data_classification="internal")
    assert EventEnvelope.model_validate_json(e.model_dump_json()) == e and e.event_version == 1

async def test_emit_optional_swallows_publish_error():
    pub = InMemoryEventPublisher(); pub.fail = True
    ctx = EventContext(correlation_id="c", conversation_id="v", insured_person_id="P001")
    await emit(ctx, pub, "assistant.response.sent", {}, actor_type="agent", data_classification="internal")
    with pytest.raises(EventPublishError):
        await emit(ctx, pub, "callback.requested", {}, actor_type="tool", data_classification="personal", required=True)
```

- [ ] **Step 2: Run** `uv run pytest tests/unit/test_event_contracts.py -v` → FAIL.
- [ ] **Step 3: Implement** per overview. `event_id` = `uuid4().hex`; `occurred_at` = timezone-aware UTC. `KafkaEventPublisher.publish` sends to `topic_for(event.event_type)` with key `conversation_id`, value `model_dump_json().encode()`, wraps any `KafkaError`/timeout in `EventPublishError`.
- [ ] **Step 4: Run** tests → PASS.
- [ ] **Step 5: Commit** `feat(events): add event envelope, topics and publishers`

---

### Task 0.3: Database models, migration, repositories, demo seed

**Files:**
- Create: `packages/data_access/{db.py,models.py,repositories.py,__init__.py}`, `packages/domain/{models.py,enums.py,__init__.py}`, `infra/migrations/{alembic.ini,env.py,versions/0001_initial.py}`, `infra/seed/dataset.py`, `infra/seed/notices/` (empty for now)
- Test: `tests/unit/test_seed_dataset.py`, `tests/integration/test_repositories.py`

**Interfaces:**
- Consumes: `Settings.database_url`.
- Produces:
  - `make_engine(url: str) -> AsyncEngine`, `make_session_factory(engine) -> async_sessionmaker[AsyncSession]`
  - `ProfileRepository(session)`: `list_profiles() -> list[ProfileSummary]`, `get(person_id: str) -> InsuredProfile | None`
  - `BenefitRepository(session)`: `get_history(person_id: str, start: date | None, end: date | None) -> list[BenefitItem]` (sorted by date ascending, inclusive bounds)
  - `ConversationRepository(session)`: `create(session_id, conversation_id, person_id) -> None`, `get_by_session(session_id) -> SessionInfo-like row | None`
  - `infra/seed/dataset.py`: `build_dataset(seed: int = 42, size: int = 50) -> Dataset` (pure, plain dataclasses), `async load_dataset(session, ds: Dataset) -> None`
  - `UseCase`, `Intent` enums and domain models from overview.

Tables in `0001_initial.py` (Phase-1 subset of Spec 5.1): `insured_person`(id pk text, first_name, last_name, birth_date, insurance_number unique, phone, email, has_car bool, care_level int null, scenario text), `family_relation`(person_id, related_person_id, relation), `address`(id, person_id, kind home|work, street, postal_code, city, region, valid_from, valid_to null), `treatment`(id, person_id, date, provider_name, provider_type, description), `diagnosis`(id, treatment_id, icd10_code, label), `benefit_record`(id, person_id, treatment_id null, date, category, description, amount_eur numeric(10,2), provider_name), `document`(id, person_id, kind, title, content_text, source, metadata jsonb, idempotency_key unique null, created_at), `case`(id, person_id, kind, status, document_id null, idempotency_key unique null, created_at), `callback_request`(id, person_id, contact_point_id, topic, phone, preferred_time, status, idempotency_key unique, created_at), `contact_point`(id, name, kind, region, postal_code_prefix, phone, url), `conversation`(id pk, session_id unique, person_id, created_at), `message`(id, conversation_id, role, content, response_json jsonb null, created_at).

M0 dataset: only the fixed demo profiles **P001–P006** (`size` honoured from M1 on). P001 "benefits_standard" has ≥ 12 benefit records across 2024–2026 incl. at least 3 in 2025 with diagnoses; P002 "benefits_empty_2026" has none in 2026. P003–P006 get person + address only for now (filled in M1). Insurance numbers: one letter + 9 digits, fictional.

- [ ] **Step 1: Write failing unit test**

```python
pytestmark = pytest.mark.unit

def test_dataset_is_deterministic_and_has_demo_profiles():
    a, b = build_dataset(seed=42), build_dataset(seed=42)
    assert a == b
    ids = {p.id for p in a.persons}
    assert {"P001", "P002", "P003", "P004", "P005", "P006"} <= ids
    p001_2025 = [r for r in a.benefits if r.person_id == "P001" and r.date.year == 2025]
    assert len(p001_2025) >= 3
    assert not [r for r in a.benefits if r.person_id == "P002" and r.date.year == 2026]
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** `build_dataset` (Faker `de_DE`, `Faker.seed(seed)` + `random.Random(seed)`; fixed profiles hand-written). **Step 4: Run** → PASS.
- [ ] **Step 5: Write models + migration + repositories**, then the integration test (runs after Task 0.4 brings Postgres up; mark `integration`):

```python
pytestmark = pytest.mark.integration

async def test_benefit_history_filters_period(session):
    rows = await BenefitRepository(session).get_history("P001", date(2025, 1, 1), date(2025, 12, 31))
    assert rows and all(date(2025, 1, 1) <= r.date <= date(2025, 12, 31) for r in rows)
    assert rows == sorted(rows, key=lambda r: r.date)

async def test_benefit_history_only_own_person(session):
    rows = await BenefitRepository(session).get_history("P002", None, None)
    assert all(r.provider_name for r in rows)  # and none belong to P001: compare against dataset
```

  `tests/integration/conftest.py` provides `session` from `Settings().database_url`.
- [ ] **Step 6: Commit** `feat(data): add phase-1 schema, repositories and demo dataset`

---

### Task 0.4: Docker Compose stack with healthchecks

**Files:**
- Create: `infra/compose/docker-compose.yml`, `infra/compose/Dockerfile`, `infra/seed/migrate_and_seed.py`, `infra/seed/create_topics.py`
- Test: `tests/integration/test_stack.py`

**Interfaces:**
- Consumes: Task 0.2 topics, Task 0.3 migration + dataset.
- Produces: running services; `migrate_and_seed.py` (idempotent): `alembic upgrade head` → seed if `insured_person` empty → create the 6 Kafka topics if missing (aiokafka admin, 1 partition, RF 1) → `AsyncPostgresSaver.setup()` for checkpoint tables. Ingest is added in M2.

Compose services: `postgres` (postgres:17, healthcheck `pg_isready`), `chromadb` (chromadb/chroma, port 8001:8000, healthcheck on `/api/v2/heartbeat` — verify the path for the pinned image), `kafka` (apache/kafka 3.9.x, KRaft single node, listeners `PLAINTEXT://kafka:9092` + `EXTERNAL://localhost:9094`, `KAFKA_HEAP_OPTS=-Xmx512m -Xms512m`, healthcheck `kafka-broker-api-versions.sh`), `kafbat-ui` (ghcr.io/kafbat/kafka-ui, 8080, cluster `kk` → `kafka:9092`), `migration` (Dockerfile image, `python infra/seed/migrate_and_seed.py`, depends on postgres/kafka healthy, `restart: "no"`), `orchestrator-api` (uvicorn, depends on migration `service_completed_successfully` + chromadb healthy, healthcheck `/health/live`), `streamlit-ui` (depends on api healthy). All image tags pinned exactly; verify each publishes `linux/arm64`. Containers get container-internal hostnames via env overrides in compose.

Dockerfile: `python:3.13-slim`, copy `uv` binary from `ghcr.io/astral-sh/uv`, `uv sync --frozen --no-dev`, copy repo.

- [ ] **Step 1: Write the integration test**

```python
pytestmark = pytest.mark.integration

async def test_kafka_roundtrip(settings):
    pub = KafkaEventPublisher(settings.kafka_bootstrap); await pub.start()
    ctx = EventContext(correlation_id=uuid4().hex, conversation_id="it", insured_person_id=None)
    ev = ctx.new_event("assistant.response.sent", {}, actor_type="agent", data_classification="internal")
    await pub.publish(ev); await pub.stop()
    assert ev.event_id in await consume_event_ids("customer-interactions", settings, timeout_s=10)

async def test_all_topics_exist(settings):
    assert set(t.value for t in Topic) <= await list_topics(settings)
```

  `consume_event_ids` / `list_topics` helpers in `tests/integration/conftest.py`.
- [ ] **Step 2: Implement** compose, Dockerfile, scripts. (The `orchestrator-api` and `streamlit-ui` services start working in Tasks 0.8/0.9; until then comment them out.)
- [ ] **Step 3: Verify** `make up` → all services `healthy`/`exited (0)` for migration; `docker stats` total memory < 4 GB.
- [ ] **Step 4: Run** `uv run pytest -m integration -v` → PASS (incl. Task 0.3 repository tests). Open http://localhost:8080 → cluster `kk` shows 6 topics.
- [ ] **Step 5: Commit** `feat(infra): add compose stack with healthchecks, migration and topics`

---

### Task 0.5: Model gateway (PRIVATE_DATA only) and test fakes

**Files:**
- Create: `packages/model_gateway/{roles.py,registry.py,gateway.py,usage.py,__init__.py}`, `tests/fakes.py`
- Test: `tests/unit/test_model_gateway.py`, `tests/end_to_end/test_openrouter_live.py`

**Interfaces:**
- Produces: `ModelRole`, `ModelSpec`, `ModelRegistry`, `openrouter_chat_factory`, `UsageRecord`, `ModelGateway`, `GatewayError` (overview); `FakeChatModel`, `scripted_factory` (overview "Test fakes"). M0 registry fills only `PRIVATE_DATA`; other roles raise `KeyError` until M1.
- Usage extraction: `prompt_tokens`/`completion_tokens` from `AIMessage.usage_metadata`; `cost_usd` from `response_metadata["token_usage"]["cost"]` when present, else `None`.

- [ ] **Step 1: Write failing tests**

```python
pytestmark = pytest.mark.unit

def test_private_spec_sends_zdr(settings_stub):
    spec = ModelRegistry(settings_stub).spec(ModelRole.PRIVATE_DATA)
    assert spec.provider_prefs == {"zdr": True, "data_collection": "deny"}

async def test_complete_records_usage(settings_stub):
    fake = FakeChatModel([AIMessage("ok", usage_metadata={"input_tokens": 10, "output_tokens": 2, "total_tokens": 12},
                                    response_metadata={"token_usage": {"cost": 0.0001}})])
    gw = ModelGateway(ModelRegistry(settings_stub), scripted_factory({ModelRole.PRIVATE_DATA: fake}))
    usage: list[UsageRecord] = []
    msg = await gw.complete(ModelRole.PRIVATE_DATA, [HumanMessage("hi")], purpose="answer", usage=usage)
    assert msg.content == "ok" and usage[0].prompt_tokens == 10 and usage[0].cost_usd == 0.0001

async def test_structured_returns_parsed(settings_stub):
    class Out(BaseModel): x: int
    fake = FakeChatModel([Out(x=3)])
    gw = ModelGateway(ModelRegistry(settings_stub), scripted_factory({ModelRole.PRIVATE_DATA: fake}))
    assert (await gw.structured(ModelRole.PRIVATE_DATA, Out, [], purpose="route", usage=[])).x == 3
```

  `settings_stub` fixture in `tests/conftest.py` builds `Settings` with dummy values.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** `structured` uses `with_structured_output(schema, method="json_schema" if spec.strict_schema else "function_calling", include_raw=True)`; parsing failure → `GatewayError("invalid_output")`. **Step 4: Run** → PASS.
- [ ] **Step 5: Live test** (marker `e2e`): one `complete` call against the configured `MODEL_PRIVATE_DATA` returns non-empty content and `usage[0].cost_usd is not None`. Run `uv run pytest -m e2e tests/end_to_end/test_openrouter_live.py -v` with a real key → PASS. If OpenRouter returns "no endpoints found" for ZDR, pick another model in `.env` (full probe/fallback comes in M1 Task 1.1).
- [ ] **Step 6: Commit** `feat(models): add model registry and gateway with usage capture`

---

### Task 0.6: Tool contracts, registry and `get_benefit_history`

**Files:**
- Create: `packages/tool_contracts/{base.py,registry.py,benefits.py,__init__.py}`, `packages/agent_graphs/tools/{__init__.py,benefits.py}`
- Test: `tests/unit/test_tool_registry.py`

**Interfaces:**
- Consumes: `BenefitRepository.get_history`, `emit`.
- Produces: `ToolResult`, `ToolError`, `ToolSpec`, `ToolCallContext`, `ToolRegistry` (overview).
  - `BenefitHistoryInput(BaseModel)`: `start_date: date | None`, `end_date: date | None`; validator: `start_date <= end_date` (checks against today come in M5 Task 5.1).
  - `BenefitHistoryOutput(BaseModel)`: `period_start: date | None`, `period_end: date | None`, `count: int`, `items: list[BenefitItem]`
  - `BENEFIT_HISTORY_SPEC`: name `get_benefit_history`, use_cases `{BENEFIT_HISTORY}`, `data_classification="sensitive"`, `has_side_effect=False`, `timeout_s=10`, `error_codes={"invalid_arguments","timeout","db_unavailable"}`, `idempotent=True`, `display="table"`.
  - `build_tool_registry() -> ToolRegistry` in `agent_graphs/tools/__init__.py` registering all implemented tools.

- [ ] **Step 1: Write failing tests** (registry tests use a dummy tool; benefit impl test uses a fake repository injected through a `session_factory` stub)

```python
pytestmark = pytest.mark.unit

async def test_invalid_args_become_error_result(tool_ctx):
    reg = build_tool_registry()
    res = await reg.execute("get_benefit_history", {"start_date": "2025-12-31", "end_date": "2025-01-01"}, tool_ctx)
    assert res.status == "error" and res.error_code == "invalid_arguments"

async def test_timeout_becomes_error_result(tool_ctx):
    reg = ToolRegistry(); reg.register(slow_spec(timeout_s=0.01), slow_impl)
    assert (await reg.execute("slow", {}, tool_ctx)).error_code == "timeout"

async def test_person_id_comes_from_context_not_args(tool_ctx, fake_benefits):
    res = await build_tool_registry().execute("get_benefit_history", {"insured_person_id": "P002"}, tool_ctx)
    assert fake_benefits.called_with_person == tool_ctx.insured_person_id == "P001"

async def test_execute_emits_requested_and_completed(tool_ctx):
    await build_tool_registry().execute("get_benefit_history", {}, tool_ctx)
    types = [e.event_type for e in tool_ctx.publisher.events]
    assert types == ["tool.execution.requested", "tool.execution.completed"]
    assert all(e.tool_name == "get_benefit_history" for e in tool_ctx.publisher.events)

def test_openai_tool_schema_has_no_person_id():
    schema = build_tool_registry().openai_tools(["get_benefit_history"])[0]
    assert "insured_person_id" not in json.dumps(schema)
```

  Input models use `model_config = ConfigDict(extra="ignore")` so an injected `insured_person_id` argument is dropped.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(tools): add tool registry and get_benefit_history`

---

### Task 0.7: Main graph skeleton with tool agent and benefit subgraph

**Files:**
- Create: `packages/agent_graphs/{state.py,runtime.py,main_graph.py,tool_agent.py,prompts.py}`, `packages/agent_graphs/nodes/{begin_turn.py,validate_input.py,safety.py,route_intent.py,finalize.py}`, `packages/agent_graphs/subgraphs/benefit_history.py`, `packages/domain/texts.py`, `locales/de.json`
- Test: `tests/graph/test_main_graph_skeleton.py`

**Interfaces:**
- Consumes: `ModelGateway`, `ToolRegistry`, `emit`.
- Produces: `MainState`, `GraphDeps`, `TurnContext`, `build_main_graph`, `run_tool_agent`, `ToolAgentOutcome` (overview); `t()`.
- Graph: `START → begin_turn → validate_input → safety → route_intent → {benefit_history | fallback} → finalize → END`. `validate_input` (M0: empty / >2000 only, full version M1) and `safety` (M0: pass-through) set `blocked` and jump to `finalize`.
- `route_intent`: `gateway.structured(role_for(None,"route"), RouteDecision, …)` with `RouteDecision(intent: Intent, confidence: float)`. In M0 `role_for` may be a stub returning `PRIVATE_DATA`. Emits `intent.<intent>.detected` (`smalltalk_or_unclear` → `intent.unclear.detected`). `notice_objection`/`care_guidance` go to `fallback` until M2/M3.
- `fallback` node answers `t("fallback.later_phase")` or `t("fallback.unclear")`.
- `benefit_history` (thin): `run_tool_agent` with `[get_benefit_history]`, system prompt contains today's date and the rule "Antworte nur mit Fakten aus Tool-Ergebnissen". Emits `model.private.response.created`.
- `run_tool_agent`: loop up to `max_rounds`: `gateway.with_tools(...)` → if no tool calls → answer; else for each call: unknown/disallowed tool → `security.tool.denied` + error ToolMessage; else `tools.execute` and append `ToolMessage(content=result.model_dump_json())`. (Retry-once / abort / side-effect pending added in M1.)
- `begin_turn`: on a new user message sets `correlation_id = uuid4().hex`, resets per-turn fields, emits `customer.message.received` (payload: `{"chars": len(msg)}` — never the text).
- `finalize`: writes `answer` as `AIMessage`, emits `assistant.response.sent`.
- `locales/de.json` keys now: `fallback.later_phase`, `fallback.unclear`, `validation.empty`, `validation.too_long`, `errors.model_unavailable`, `disclaimer.general`.

- [ ] **Step 1: Write failing graph tests**

```python
pytestmark = pytest.mark.graph

async def test_benefit_question_runs_tool_and_answers(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [
        RouteDecision(intent=Intent.BENEFIT_HISTORY, confidence=0.9),
        AIMessage("", tool_calls=[{"name": "get_benefit_history", "args": {"start_date": "2025-01-01", "end_date": "2025-12-31"}, "id": "c1"}]),
        AIMessage("2025 hatten Sie 3 Behandlungen."),
    ])
    out = await graph_env.run("Welche Behandlungen hatte ich 2025?")
    assert out["answer"] == "2025 hatten Sie 3 Behandlungen."
    assert out["tool_results"][0]["tool_name"] == "get_benefit_history"
    assert graph_env.event_types() == ["customer.message.received", "intent.benefit_history.detected",
        "tool.execution.requested", "tool.execution.completed", "model.private.response.created", "assistant.response.sent"]
    assert graph_env.causation_is_linear()

async def test_empty_message_reaches_no_model(graph_env):
    out = await graph_env.run("   ")
    assert out["blocked"] and out["answer"] == t("validation.empty") and graph_env.model_calls() == 0

async def test_later_phase_intent_gets_fixed_text(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [RouteDecision(intent=Intent.LATER_PHASE, confidence=0.9)])
    assert (await graph_env.run("Ich will einen Arzttermin")) ["answer"] == t("fallback.later_phase")

async def test_raw_message_text_not_in_events(graph_env):
    graph_env.script(ModelRole.PRIVATE_DATA, [RouteDecision(intent=Intent.UNCLEAR, confidence=0.5)])
    await graph_env.run("Mein Geheimnis ist 4711")
    assert "4711" not in json.dumps([e.model_dump(mode="json") for e in graph_env.events()])
```

  `graph_env` fixture (`tests/graph/conftest.py`): builds `GraphDeps` with `scripted_factory`, `InMemoryEventPublisher`, fake benefit session factory, `InMemorySaver`; `.run(text)` invokes with a fixed `thread_id` and a fresh `TurnContext`.
- [ ] **Step 2: Run** `uv run pytest tests/graph -v` → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(graph): add main graph skeleton with benefit history subgraph`

---

### Task 0.8: FastAPI app, ChatService and NDJSON streaming

**Files:**
- Create: `apps/orchestrator_api/{main.py,contracts.py,service.py,deps.py,routes/{health.py,profiles.py,sessions.py,chat.py}}`
- Test: `tests/contract/test_api_contract.py`, `tests/unit/test_chat_service.py`

**Interfaces:**
- Consumes: `build_main_graph`, repositories, `KafkaEventPublisher`, `AsyncPostgresSaver`.
- Produces: contracts and endpoints from the overview.
  - `ChatService(graph, deps: GraphDeps, session_factory)`: `async stream_message(req: ChatRequest) -> AsyncIterator[dict]` yielding NDJSON line dicts.
  - Streaming: `graph.astream(input, config={"configurable": {"thread_id": conversation_id}}, context=turn, stream_mode=["updates", "custom"], subgraphs=True)`. Each `updates` chunk → one `GraphStep(status="completed")` with `label` from `STEP_LABELS: dict[str, str]` (German UI labels, e.g. `"route_intent": "Anliegen wird erkannt"`) and `duration_ms` measured between chunks; `custom` chunks → `GraphStep(status="info", detail=…)` (used by RAG in M2). After the stream: read final state via `graph.aget_state`, build `ChatResponse` (usage from `turn.usage`), yield `final`.
  - Unexpected exception → log with traceback, yield `{"type":"error","code":"internal","message": t("errors.internal")}`.
  - Lifespan creates engine, publisher (`start()`), checkpointer (`AsyncPostgresSaver.from_conn_string`), graph; `/health/ready` checks Postgres `SELECT 1`, Chroma heartbeat, Kafka publisher started.
  - `POST /sessions`: profile must exist (404 otherwise), creates `conversation` row with new `session_id` + `conversation_id`.
  - `POST /chat`: `StreamingResponse(media_type="application/x-ndjson")`; unknown session → 404. (Profile/session mismatch → M1.)
  - `ChatService` stores each turn in `message`: the user text (role `user`) and the final `ChatResponse` JSON (role `assistant`, `response_json`). Postgres is the place where message text is kept; Kafka events never contain it.

- [ ] **Step 1: Write failing tests** (TestClient with dependency overrides: fake graph env from Task 0.7 fixtures, in-memory session store)

```python
pytestmark = pytest.mark.contract

def test_chat_streams_steps_then_final(client, session_p001):
    lines = [json.loads(l) for l in client.post("/chat", json={"session_id": session_p001, "insured_person_id": "P001",
             "message": "Welche Behandlungen hatte ich 2025?"}).iter_lines() if l]
    assert lines[-1]["type"] == "final" and all(l["type"] == "step" for l in lines[:-1])
    resp = ChatResponse.model_validate(lines[-1]["response"])
    assert resp.tool_results[0].tool_name == "get_benefit_history" and resp.usage.total_tokens > 0
    assert any(l["step"]["node"] == "route_intent" for l in lines[:-1])

def test_unknown_session_is_404(client):
    assert client.post("/chat", json={"session_id": "nope", "insured_person_id": "P001", "message": "x"}).status_code == 404

def test_profiles_list(client):
    assert {"P001", "P002"} <= {p["id"] for p in client.get("/profiles").json()}
```

- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5:** Enable the `orchestrator-api` service in compose; `make up`; `curl -N -X POST localhost:8000/chat …` after `POST /sessions` prints step lines and a final line.
- [ ] **Step 6: Commit** `feat(api): add FastAPI orchestrator with NDJSON chat stream`

---

### Task 0.9: Streamlit thin UI

**Files:**
- Create: `apps/streamlit_ui/{app.py,api_client.py,views/{chat.py,tool_results.py,steps.py}}`
- Test: `tests/unit/test_api_client.py`, `tests/unit/test_streamlit_app.py`

**Interfaces:**
- Consumes: API endpoints + contracts.
- Produces: `ApiClient(base_url)`: `list_profiles() -> list[ProfileSummary]`, `create_session(person_id) -> SessionInfo`, `stream_chat(req: ChatRequest) -> Iterator[StepLine | FinalLine | ErrorLine]` (httpx stream, `iter_lines`, parse each JSON line into the pydantic line models `StepLine`, `FinalLine`, `ErrorLine` defined in `apps/orchestrator_api/contracts.py`).
- UI: sidebar profile `selectbox` (display_name + scenario); changing the profile creates a new session and clears history. Chat input → `st.status("Anfrage läuft …")` showing each step label as it arrives → assistant message; below it an expander "Tool-Ergebnisse" rendering `display="table"` results with `st.dataframe(facts["items"])`, others with `st.json`. Footer disclaimer `t("disclaimer.general")`. History kept in `st.session_state["history"]` as list of `(user_text, ChatResponse)`.

- [ ] **Step 1: Write failing tests**

```python
pytestmark = pytest.mark.unit

def test_stream_parsing(httpx_mock_ndjson):
    lines = list(ApiClient("http://api").stream_chat(ChatRequest(session_id="s", insured_person_id="P001", message="x")))
    assert isinstance(lines[0], StepLine) and isinstance(lines[-1], FinalLine)

def test_app_renders_answer(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file("apps/streamlit_ui/app.py").run()
    at.chat_input[0].set_value("Welche Behandlungen hatte ich 2025?").run()
    assert any("Antwort" in m.markdown[0].value for m in at.chat_message)
```

  `httpx_mock_ndjson` uses `httpx.MockTransport`; `ApiClient` accepts an optional `transport`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** → PASS.
- [ ] **Step 5:** Enable `streamlit-ui` in compose (`API_BASE_URL=http://orchestrator-api:8000`), `make up`, open http://localhost:8501, choose P001, ask the question → steps, answer and table visible.
- [ ] **Step 6: Commit** `feat(ui): add Streamlit chat with steps and tool results`

---

### Task 0.10: Skeleton end-to-end test

**Files:**
- Test: `tests/end_to_end/test_skeleton.py`, `tests/end_to_end/conftest.py`

**Interfaces:**
- Consumes: running stack (`make up`), real OpenRouter key; helper `consume_events(correlation_id, settings, timeout_s) -> list[EventEnvelope]` reading all 6 topics from the beginning, shared with integration tests.

- [ ] **Step 1: Write the test**

```python
pytestmark = pytest.mark.e2e

def test_benefit_question_end_to_end(api, settings):
    s = api.post("/sessions", json={"insured_person_id": "P001"}).json()
    lines = ndjson(api.post("/chat", json={"session_id": s["session_id"], "insured_person_id": "P001",
                                           "message": "Welche Behandlungen hatte ich 2025?"}))
    resp = ChatResponse.model_validate(lines[-1]["response"])
    items = resp.tool_results[0].facts["items"]
    assert resp.tool_results[0].status == "success" and items
    assert all(i["date"].startswith("2025") for i in items)
    events = consume_events(correlation_of(resp, settings), settings, timeout_s=15)
    types = [e.event_type for e in events]
    assert types[0] == "customer.message.received" and types[-1] == "assistant.response.sent"
    assert {e.correlation_id for e in events} == {events[0].correlation_id}
    assert all(b.causation_id == a.event_id for a, b in zip(events, events[1:]))
```

  `correlation_of` finds the correlation ID via the `customer.message.received` event of this `conversation_id`.
- [ ] **Step 2: Run** `make up && uv run pytest -m e2e tests/end_to_end/test_skeleton.py -v` → PASS (fix any integration issue found; this is the point of M0).
- [ ] **Step 3: Manual check:** Kafbat UI → topic `customer-interactions` shows the two customer events with the same `correlation_id`.
- [ ] **Step 4: Commit** `test(e2e): add walking-skeleton end-to-end test`
