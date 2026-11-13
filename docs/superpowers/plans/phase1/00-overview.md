# Phase 1 – Health Insurance Agent App Implementation Plan (Overview)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Read this overview before any milestone file: every task implicitly includes the Global Constraints and uses the Shared Interfaces defined here.

**Goal:** Build Phase 1 of the fictional health-insurance chat prototype on the full stack (Streamlit, FastAPI, LangChain, LangGraph + Postgres checkpointer, ChromaDB, PostgreSQL, Kafka, Kafbat UI) so that it fully satisfies the Sprint 2 course project.

**Architecture:** A walking skeleton (M0) pushes one real question through every service first; later milestones deepen it one use case at a time. A central LangGraph main graph (validate → safety → route → use-case subgraph → finalize) runs inside FastAPI, streams steps as NDJSON to Streamlit, calls models only through a `ModelGateway` governed by a per-use-case `ModelPolicy`, executes tools only through a validating `ToolRegistry`, and publishes every step as an `EventEnvelope` to Kafka.

**Tech Stack:** Python 3.13, uv, FastAPI, Uvicorn, Streamlit, httpx, Pydantic v2, pydantic-settings, SQLAlchemy 2 (async, psycopg 3), Alembic, LangChain + langchain-openai (OpenRouter), LangGraph + langgraph-checkpoint-postgres, chromadb (HTTP client), aiokafka, structlog, pypdf, python-dateutil, holidays, Faker, ragas, pytest + pytest-asyncio, ruff. Docker Compose with apache/kafka (KRaft), ghcr.io/kafbat/kafka-ui, postgres:17, chromadb/chroma.

**Spec:** `docs/superpowers/specs/2026-10-30-phase1-walking-skeleton-design.md` (design, binding order and decisions) and `docs/krankenkassenapp_prototyp_gesamtspezifikation_v2.md` (full specification, "Spec" below). Executors read both.

## Milestone files

| File | Milestone | Done when |
|---|---|---|
| `01-m0-walking-skeleton.md` | M0 | "Welche Behandlungen hatte ich 2025?" answered end to end; Kafbat shows the chain |
| `02-m1-platform-core.md` | M1 | 3 roles, policy, confirmations, validation, safety, rate limit, 50-profile seed, logging |
| `03-m2-rag.md` | M2 + M2a | RAG subgraph with query translation, sources + RAG view in UI, first RAGAs run |
| `04-m3-care-guide.md` | M3 | Use case 6 incl. crisis text and confirmed callback |
| `05-m4-notice-objection.md` | M4 | Use case 5 incl. upload, data review, deadline, confirmed draft |
| `06-m5-m6-benefits-and-ui.md` | M5 + M6 | Use case 1 complete; costs, help, export, injection hardening, demo reset |
| `07-m7-m8-quality-and-delivery.md` | M7 + M8 | Full tests, model eval, full RAGAs, README, demo script |

Order is binding (design §5). Each milestone ends with: all `unit` and `graph` tests green, `make up` healthy, the milestone's demo works.

## Global Constraints

- Python **3.13** for all self-built services; one `pyproject.toml`; dependencies pinned exactly (`uv add --bounds exact …`), `uv.lock` committed.
- Runtime config only via `pydantic-settings` and `.env`; `.env.example` committed, `.env` git-ignored. The OpenRouter key never appears in logs, Kafka events, API responses or the UI.
- All chat and embedding models go through OpenRouter at `https://openrouter.ai/api/v1` using LangChain `ChatOpenAI` / `OpenAIEmbeddings`; no local model server.
- Every `PRIVATE_DATA` request sends `"provider": {"zdr": true, "data_collection": "deny"}`; fallback mode `no_training_only` sends only `"data_collection": "deny"` and is logged at startup (design 6.12).
- Benefit, diagnosis and notice data reach no role other than `PRIVATE_DATA` (Spec 4.7, design 6.11).
- No action with external effect (callback request, saving an objection draft / document / case) runs without explicit confirmation via LangGraph `interrupt()` (Spec 2.3).
- `ChatInput`: message not empty, max **2,000** characters, control characters stripped, profile ID must belong to the session; uploads only PDF or plain text, max **5 MB** (Spec 4.8). Invalid input reaches no model and publishes `input.validation.failed`.
- An invalid tool call is returned to the model once with a correction instruction; the second invalid attempt ends the turn in a controlled way (Spec 4.9). A timeout never causes a data change. Technical details never appear in the customer chat.
- Write actions fail closed: if their audit event cannot be published, the transaction rolls back (Spec 4.9, 6.5 Phase-1 variant: publish before commit).
- Kafka topics exactly: `customer-interactions`, `agent-decisions`, `tool-executions`, `domain-events`, `security-events`, `dead-letter-events`.
- Event envelope fields exactly as Spec 6.2 (mandatory + optional list). Versioned JSON, `event_version` starts at `1`.
- No business logic in API routes; models never write to the database; no free SQL or shell tools.
- Structured JSON logs (structlog); never log system prompts, model reasoning, or secrets.
- Customer-facing text is German, short, active sentences (Spec 2.6); every fixed text (crisis, confirmations, validation errors, fallbacks, disclaimers) comes from `locales/de.json`. Code, comments, docstrings, README, demo notes, commit messages: English (design 6.16).
- Every factual statement carries its origin: a tool result or a numbered source; unsupported statements are labelled general information (Spec 2.7). Citation markers `[n]` only for sources in `sources`.
- Chunking: legal texts one chunk per paragraph section (Absatz) plus the § heading; other texts `RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)` (Spec 5.6).
- Chunk metadata: `chunk_id, collection, source, url, title, section, as_of, lang, doc_type, embedding_model` (+ `content_hash`, design 6.17 / M2).
- Embedding model start value `openai/text-embedding-3-small`; Chroma collections use cosine distance.
- RAGAs test set: ≥ **30** questions per Phase-1 collection (`legal_knowledge`, `care_knowledge`), generated by the RAGAs test-set generator, ~15 hand-checked (design 6.14).
- All containers must have ARM64 images; the stack must run on a 16 GB M2 MacBook and on WSL2.
- Customer-facing disclaimer: all data fictional; no diagnosis, no individual treatment advice, no legal advice.

## Review Focus

Inputs the spec implies but no feature test naturally covers. Each line has a pinned test in the owning task.

1. **The OpenRouter budget cap is hit (HTTP 402) or the model times out mid-turn** → the person gets a calm German message (`errors.model_unavailable`), no partial benefit table, no invented facts. Test: M1 Task 1.3 `test_budget_exhausted_maps_to_gateway_error` + `test_graph_turn_with_gateway_error_returns_fixed_text`.
2. **Double-click on "Bestätigen" or a stale confirmation after a restart** → exactly one callback / one saved document; the second request gets HTTP 409. Tests: M1 Task 1.4 `test_confirm_twice_returns_409`, M3 Task 3.4 `test_request_callback_is_idempotent`.
3. **Kafka is down while chatting** → read-only answers still arrive; write actions refuse and say so. Tests: M0 Task 0.2 `test_emit_optional_swallows_publish_error`, M3 Task 3.4 `test_callback_rolls_back_when_audit_fails`.
4. **The person changes topic in the middle of a multi-turn flow** (care questions → "Zeig mir meine Leistungen") → the router switches instead of staying stuck. Test: M3 Task 3.1 `test_router_switches_topic_mid_care_flow`.
5. **An uploaded file is a scanned PDF without text, or not a notice at all** → "unreadable" / "not a notice" message, no deadline. Tests: M4 Task 4.1 `test_scanned_pdf_is_rejected_as_unreadable`, M4 Task 4.3 `test_non_notice_document_stops_flow`.

---

## Repository layout (decided)

One Python distribution `kk-app` built with hatchling. Each directory below is a top-level import package (hatch `packages = [...]` maps `packages/domain` → `import domain`).

```text
pyproject.toml  uv.lock  Makefile  .env.example
apps/orchestrator_api/      FastAPI app, ChatService, API contracts
apps/streamlit_ui/          Streamlit app, API client, view components, export
packages/app_settings/      Settings (pydantic-settings)
packages/domain/            pure domain models + logic (deadlines, benefits grouping, care rules, texts)
packages/event_contracts/   EventEnvelope, topics, EventContext, publishers, emit()
packages/model_gateway/     ModelRole, ModelRegistry, ModelGateway, ModelPolicy, usage
packages/tool_contracts/    ToolSpec, ToolResult, ToolRegistry, tool I/O models
packages/data_access/       SQLAlchemy models, engine/session, repositories
packages/security/          ChatInput validation, safety rules, cloud filter, rate limiter
packages/rag/               chunking, KnowledgeStore, fusion, citations, RAG graph
packages/agent_graphs/      MainState, main graph, nodes, subgraphs, tool implementations
packages/observability/     structlog setup, redaction
infra/compose/              docker-compose.yml, Dockerfile, kafka/kafbat config
infra/migrations/           Alembic env + versions
infra/seed/                 dataset generator, notices/, migrate_and_seed.py, ingest_knowledge.py, reset_demo.py
knowledge/                  legal_knowledge/, care_knowledge/ (+ sources.yaml)
locales/de.json
scripts/                    fetch_knowledge.py, generate_testset.py, eval_rag.py, eval_models.py
tests/                      unit/ graph/ contract/ integration/ end_to_end/ model_evaluation/ rag_evaluation/ fakes.py conftest.py
```

`outbox_worker`, `appointment_service`, `hospital_service`, `health_knowledge`, `glossary` are not created in Phase 1.

Pytest markers (in `pyproject.toml`): `unit`, `graph`, `contract`, `integration` (needs `make up`), `e2e` (needs `make up` + real OpenRouter), `eval`. Default `addopts = "-m 'unit or graph or contract'"`.

Host ports: API 8000, Streamlit 8501, Postgres 5432, Chroma 8001→8000, Kafka external listener 9094 (internal `kafka:9092`), Kafbat 8080.

## Shared Interfaces

Tasks reference these by name. Signatures are binding; bodies are the implementer's.

### app_settings

```python
class Settings(BaseSettings):            # env_file=".env", extra="ignore"
    openrouter_api_key: SecretStr
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    model_private_data: str
    model_cloud_standard: str
    model_cloud_reasoning: str
    embedding_model: str = "openai/text-embedding-3-small"
    private_route_mode: Literal["zdr", "no_training_only"] = "zdr"
    database_url: str                    # postgresql+psycopg://kk:kk@localhost:5432/kk
    checkpoint_db_url: str               # postgresql://kk:kk@localhost:5432/kk
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    kafka_bootstrap: str = "localhost:9094"
    rate_limit_capacity: int = 10
    rate_limit_refill_per_s: float = 0.2
    rag_min_score: float = 0.35
    model_timeout_s: float = 60.0
    model_max_retries: int = 2
    locales_dir: Path = Path("locales")
    app_profile: Literal["local", "demo"] = "local"
    api_base_url: str = "http://localhost:8000"   # used by Streamlit
    capture_cloud_prompts: bool = False          # test-only, M7 Task 7.3; honoured only when app_profile == "local"
def get_settings() -> Settings            # functools.lru_cache
```

### domain

```python
class UseCase(StrEnum): BENEFIT_HISTORY="benefit_history"; NOTICE_OBJECTION="notice_objection"; CARE_GUIDANCE="care_guidance"
class Intent(StrEnum): BENEFIT_HISTORY="benefit_history"; NOTICE_OBJECTION="notice_objection"; CARE_GUIDANCE="care_guidance"; LATER_PHASE="later_phase"; UNCLEAR="smalltalk_or_unclear"
def t(key: str, **params: str) -> str     # domain/texts.py; dotted key into locales/de.json; KeyError if missing
# domain/models.py
class ProfileSummary(BaseModel): id: str; display_name: str; scenario: str
class InsuredProfile(BaseModel): id: str; first_name: str; last_name: str; birth_date: date; insurance_number: str; phone: str; has_car: bool; care_level: int | None; home_postal_code: str; home_city: str; region: str
class BenefitItem(BaseModel): date: date; category: str; description: str; provider_name: str; amount_eur: Decimal; icd10_codes: list[str]; diagnosis_labels: list[str]
class DocumentSummary(BaseModel): id: str; kind: Literal["notice", "objection_draft"]; title: str; created_at: datetime; source: Literal["seed", "upload", "generated"]
```

### event_contracts

```python
class EventEnvelope(BaseModel):
    event_id: str; event_type: str; event_version: int = 1; occurred_at: datetime
    correlation_id: str; causation_id: str | None; conversation_id: str
    insured_person_id: str | None; use_case: str | None
    actor_type: Literal["customer", "agent", "system", "tool"]
    source_service: str = "orchestrator-api"
    data_classification: Literal["public", "internal", "personal", "sensitive"]
    payload: dict[str, Any]
    model_route: str | None = None; tool_name: str | None = None; idempotency_key: str | None = None
    consent_reference: str | None = None; confirmation_reference: str | None = None
    status: str | None = None; error_code: str | None = None
class Topic(StrEnum)                      # the 6 topic names
EVENT_TOPICS: dict[str, Topic]            # every Phase-1 event type (catalog below) → topic
def topic_for(event_type: str) -> Topic   # KeyError for unknown types
class EventContext:
    def __init__(self, *, correlation_id: str, conversation_id: str, insured_person_id: str | None,
                 use_case: str | None = None, last_event_id: str | None = None): ...
    last_event_id: str | None; use_case: str | None
    def new_event(self, event_type: str, payload: dict, *, actor_type: str, data_classification: str, **optional) -> EventEnvelope
        # causation_id = self.last_event_id; then self.last_event_id = new event_id
class EventPublishError(Exception)
class EventPublisher(Protocol):
    async def publish(self, event: EventEnvelope) -> None
class KafkaEventPublisher:               # aiokafka; key = conversation_id; send_and_wait timeout 5 s
    def __init__(self, bootstrap: str): ...; async def start(self) -> None; async def stop(self) -> None
class InMemoryEventPublisher:            # tests: .events list; .fail = True makes publish raise EventPublishError
async def emit(ctx: EventContext, publisher: EventPublisher, event_type: str, payload: dict, *,
               actor_type: str, data_classification: str, required: bool = False, **optional) -> EventEnvelope
    # required=False: log EventPublishError and continue; required=True: re-raise
```

**Event catalog (Phase 1) → topic.** customer-interactions: `customer.message.received`, `assistant.response.sent`, `action.confirmation.requested`, `action.confirmation.granted`, `action.confirmation.rejected`. agent-decisions: `intent.benefit_history.detected`, `intent.notice_objection.detected`, `intent.care_guidance.detected`, `intent.later_phase.detected`, `intent.unclear.detected`, `model.usage.recorded`, `model.private.response.created`, `rag.query.rewritten`, `rag.retrieval.completed`, `rag.context.graded`, `rag.answer.created`, `care.role.clarified`, `care.needs.collected`, `care.knowledge.retrieved`, `care.next_steps.created`, `notice.analysis.requested`, `notice.content.extracted`, `deadline.calculated`. tool-executions: `tool.execution.requested`, `tool.execution.completed`, `tool.execution.failed` (the tool goes in `tool_name`; this replaces the per-tool names in Spec stories). domain-events: `notice.data.confirmed`, `objection.draft.created`, `document.saved`, `document.uploaded`, `callback.requested`. security-events: `input.validation.failed`, `security.crisis.detected`, `security.injection.detected`, `security.foreign_profile.denied`, `security.tool.denied`, `security.policy.violation`. dead-letter-events: none in Phase 1 (topic created only).

### model_gateway

```python
class ModelRole(StrEnum): PRIVATE_DATA="PRIVATE_DATA"; CLOUD_STANDARD="CLOUD_STANDARD"; CLOUD_REASONING="CLOUD_REASONING"
class ModelSpec(BaseModel): role: ModelRole; model_name: str; base_url: str; provider_prefs: dict; supports_tools: bool = True; strict_schema: bool = True; reasoning: dict | None = None; timeout_s: float; max_retries: int
class ModelRegistry:
    def __init__(self, settings: Settings): ...
    def spec(self, role: ModelRole) -> ModelSpec
ChatFactory = Callable[[ModelSpec], BaseChatModel]
def openrouter_chat_factory(settings: Settings) -> ChatFactory   # ChatOpenAI(model, base_url, api_key, timeout, max_retries, extra_body={"provider": prefs, "usage": {"include": True}, + reasoning})
class UsageRecord(BaseModel): role: ModelRole; model: str; purpose: str; prompt_tokens: int; completion_tokens: int; cost_usd: float | None
class GatewayError(Exception): code: Literal["timeout", "budget_exhausted", "rate_limited", "unavailable", "invalid_output"]
class ModelGateway:
    def __init__(self, registry: ModelRegistry, factory: ChatFactory): ...
    async def complete(self, role, messages: list[BaseMessage], *, purpose: str, usage: list[UsageRecord]) -> AIMessage
    async def with_tools(self, role, messages, tools: list[dict], *, purpose: str, usage: list[UsageRecord]) -> AIMessage
    async def structured(self, role, schema: type[T], messages, *, purpose: str, usage: list[UsageRecord]) -> T
    # each call appends one UsageRecord to `usage`; maps provider errors to GatewayError
# policy.py
class PolicyViolation(Exception)
class UseCasePolicy(BaseModel): use_case: UseCase; roles: dict[str, ModelRole]; allowed_tools: frozenset[str]; cloud_fields: frozenset[str]; confirmation_tools: frozenset[str]; max_runtime_s: int
POLICIES: dict[UseCase, UseCasePolicy]
ORCHESTRATION_ROLES: dict[str, ModelRole]   # {"route": PRIVATE_DATA, "safety": PRIVATE_DATA}
def role_for(use_case: UseCase | None, purpose: str) -> ModelRole     # PolicyViolation if purpose not allowed
def assert_tool_allowed(use_case: UseCase, tool_name: str) -> None
```

Purposes used: `route`, `safety`, `answer`, `extract`, `care_collect`, `reasons`, `rag_contextualize`, `rag_translate`, `rag_grade`, `rag_answer`.

### tool_contracts

```python
class ToolResult(BaseModel): tool_name: str; status: Literal["success", "error", "rejected"]; facts: dict[str, Any] = {}; error_code: str | None = None; display: Literal["table", "kv", "text"] = "kv"
class ToolError(Exception): def __init__(self, code: str, message: str = ""): ...
@dataclass(frozen=True)
class ToolSpec: name: str; purpose: str; input_model: type[BaseModel]; output_model: type[BaseModel]; use_cases: frozenset[UseCase]; data_classification: str; has_side_effect: bool; timeout_s: float; error_codes: frozenset[str]; idempotent: bool; display: str = "kv"
@dataclass
class ToolCallContext: insured_person_id: str; conversation_id: str; events: EventContext; publisher: EventPublisher; session_factory: async_sessionmaker; today: date; idempotency_key: str | None = None; extras: dict = field(default_factory=dict)   # e.g. {"gateway": ModelGateway, "usage": list} for tools that call a model (M4)
ToolImpl = Callable[[BaseModel, ToolCallContext], Awaitable[BaseModel]]
class ToolRegistry:
    def register(self, spec: ToolSpec, impl: ToolImpl) -> None
    def spec(self, name: str) -> ToolSpec                       # KeyError if unknown
    def openai_tools(self, names: Iterable[str]) -> list[dict]  # convert_to_openai_tool on input_model with spec name + purpose
    async def execute(self, name: str, raw_args: dict, ctx: ToolCallContext) -> ToolResult
        # emits tool.execution.requested → completed|failed; ValidationError → error_code "invalid_arguments";
        # asyncio.timeout(spec.timeout_s) → "timeout"; ToolError → its code; never raises for these
```

The person ID is never a tool argument: tools read it from `ToolCallContext`.

### agent_graphs

```python
class MainState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    insured_person_id: str; conversation_id: str; correlation_id: str
    active_use_case: str | None; awaiting_input: bool; intent: str | None
    answer: str | None; sources: list[dict]; tool_results: list[dict]; rag_trace: dict | None
    pending: dict | None          # PendingAction.model_dump()
    decision: dict | None         # resume value
    blocked: bool
    care: dict; notice: dict; document_id: str | None
@dataclass
class GraphDeps: gateway: ModelGateway; tools: ToolRegistry; publisher: EventPublisher; session_factory: async_sessionmaker; store: "KnowledgeStore | None"; settings: Settings
@dataclass
class TurnContext: events: EventContext; usage: list[UsageRecord]; today: date; deps: GraphDeps
    # passed as LangGraph runtime context: graph.astream(..., context=TurnContext(...)); nodes take `runtime: Runtime[TurnContext]`
def build_main_graph(deps: GraphDeps, checkpointer: BaseCheckpointSaver) -> CompiledStateGraph
class PendingAction(BaseModel): confirmation_id: str; kind: Literal["action", "data_review"]; tool_name: str | None; args: dict; summary: str; data: dict; requested_event_id: str | None = None
ResumeValue = {"confirmation_id": str, "decision": Literal["approve", "reject"], "corrections": dict}
class ToolAgentOutcome(BaseModel): answer: str | None; tool_results: list[ToolResult]; pending: PendingAction | None; aborted: bool
async def run_tool_agent(*, turn: TurnContext, use_case: UseCase, system_prompt: str, messages: list[BaseMessage], insured_person_id: str, conversation_id: str, max_rounds: int = 3) -> ToolAgentOutcome
```

Per-turn fields (`answer`, `sources`, `tool_results`, `rag_trace`, `blocked`, `intent`) are reset by `begin_turn`. Nodes that update lists return the full new list (no reducers).

**Confirmation rule (important):** LangGraph re-runs a node from its start on resume. Therefore the event `action.confirmation.requested` is emitted in `prepare_confirmation`, and only `await_confirmation` calls `interrupt()`. `requested_event_id` travels in the interrupt payload so the resumed turn continues the causation chain.

### rag

```python
class ChunkMetadata(BaseModel): chunk_id: str; collection: str; source: str; url: str; title: str; section: str; as_of: str; lang: str = "de"; doc_type: Literal["law", "info", "leaflet"]; embedding_model: str; content_hash: str
class Chunk(BaseModel): id: str; text: str; metadata: ChunkMetadata
class Hit(BaseModel): chunk_id: str; text: str; metadata: ChunkMetadata; score: float     # score = 1 - cosine distance
class Source(BaseModel): number: int; title: str; url: str; excerpt: str; score: float; as_of: str; collection: str; section: str
class HitView(BaseModel): number: int | None; title: str; section: str; score: float
class RagTrace(BaseModel): original_question: str; standalone_question: str; variants: list[str]; step_back: str | None; hits_per_query: dict[str, list[HitView]]; fused: list[HitView]; grade_sufficient: bool; grade_reason: str
class RagRequest(BaseModel): question: str; history: list[tuple[str, str]]; collection: Literal["legal_knowledge", "care_knowledge"]; use_case: UseCase; extra_facts: dict = {}; answer_instructions: str = ""; use_translation: bool = True; k_per_query: int = 5; final_k: int = 6
class RagResult(BaseModel): status: Literal["answered", "insufficient"]; answer: str; sources: list[Source]; trace: RagTrace
async def run_rag(turn: TurnContext, req: RagRequest, config: RunnableConfig | None = None) -> RagResult
```

### orchestrator_api contracts

```python
class GraphStep(BaseModel): node: str; label: str; status: Literal["completed", "failed", "info"]; duration_ms: int | None; detail: dict = {}
class Usage(BaseModel): calls: list[UsageRecord]; total_tokens: int; total_cost_usd: float
class Confirmation(BaseModel): confirmation_id: str; kind: Literal["action", "data_review"]; summary: str; data: dict
class ChatResponse(BaseModel): conversation_id: str; answer: str; sources: list[Source]; tool_results: list[ToolResult]; steps: list[GraphStep]; usage: Usage | None; pending_confirmation: Confirmation | None; rag_trace: RagTrace | None; blocked: bool = False
class ChatRequest(BaseModel): session_id: str; insured_person_id: str; message: str; document_id: str | None = None
class ConfirmRequest(BaseModel): session_id: str; insured_person_id: str; confirmation_id: str; decision: Literal["approve", "reject"]; corrections: dict = {}
class SessionCreate(BaseModel): insured_person_id: str
class SessionInfo(BaseModel): session_id: str; conversation_id: str; insured_person_id: str
# NDJSON lines: {"type": "step", "step": GraphStep} | {"type": "final", "response": ChatResponse} | {"type": "error", "code": str, "message": str}
```

Endpoints: `GET /health/live`, `GET /health/ready`, `GET /profiles`, `POST /sessions`, `POST /chat` (NDJSON), `POST /chat/confirm` (NDJSON, 409 if not pending), `GET /sessions/{session_id}/documents` (M4), `POST /documents` (multipart, M4).

## Test fakes (`tests/fakes.py`, created in M0 Task 0.5, extended later)

- `FakeChatModel(BaseChatModel)`: constructed with a list of scripted outputs (`AIMessage` or a Pydantic instance); `bind_tools()` returns self; `with_structured_output(schema, include_raw=True, **kw)` returns a runnable yielding `{"raw": AIMessage(usage_metadata=…), "parsed": next_output, "parsing_error": None}`; records every received message list in `.calls`.
- `scripted_factory(by_role: dict[ModelRole, FakeChatModel]) -> ChatFactory`.
- `FakeKnowledgeStore` (M2): returns preset hits per (collection, query substring).
- Graph tests use `InMemorySaver` and `InMemoryEventPublisher`.
