# Architecture

Phase 1 is done. Phase 2 is partly done (the profile memory is open).

All data in this project is fictional.

## Services

```mermaid
flowchart LR
    U[Insured person] --> UI[Streamlit :8501]
    UI -- HTTP / NDJSON --> API[FastAPI orchestrator :8000]

    subgraph API_PROC[orchestrator-api process]
        API --> LG[LangGraph main graph]
        LG --> SAFE[validate_input + safety]
        LG --> ROUTE[route_intent]
        ROUTE --> SG1[benefit_history]
        ROUTE --> SG5[notice_objection]
        ROUTE --> SG6[care_guidance]
        ROUTE --> SG7[master_data_change]
        SG5 --> RAG[RAG subgraph]
        SG6 --> RAG
        LG --> CONF[prepare / await / execute confirmation]
        LG --> GW[ModelGateway + ModelPolicy]
        LG --> TR[ToolRegistry]
    end

    GW --> OR[OpenRouter]
    OR --> M1[PRIVATE_DATA - ZDR]
    OR --> M2[CLOUD_STANDARD]
    OR --> M3[CLOUD_REASONING]
    RAG --> CH[(ChromaDB)]
    RAG --> EMB[Embeddings via OpenRouter]
    TR --> PG[(PostgreSQL)]
    LG -- checkpoints --> PG
    API -- all events: audit_outbox --> PG
    PG --> OW[outbox-worker]
    OW -- in order, at least once --> K[Kafka]
    K --> KUI[Kafbat UI :8080]
    K -- consumer group service-cockpit --> SW[service-worker]
    SW -- service_inbox, service_event_log --> PG
    SC[service-cockpit :8502] --> PG
    MIG[migration job] --> PG
    MIG --> K
    MIG --> CH
```

| Service | Image | Purpose |
|---|---|---|
| `postgres` | postgres:17.6 | Domain data with `master_data_history`, event outbox (`audit_outbox`), conversations, messages, LangGraph checkpoints, cockpit read model |
| `chromadb` | chromadb/chroma:1.5.9 | `legal_knowledge`, `care_knowledge` (cosine) |
| `kafka` | apache/kafka:3.9.1 (KRaft) | Six audit topics |
| `kafbat-ui` | ghcr.io/kafbat/kafka-ui:v1.4.2 | Read the event chains |
| `migration` | app image | Alembic migration, seed, topics, checkpoint tables, knowledge ingest (idempotent) |
| `orchestrator-api` | app image | FastAPI + LangGraph |
| `streamlit-ui` | app image | Chat UI |
| `outbox-worker` | app image | Publishes `audit_outbox` to Kafka, oldest event first. Exactly one instance, so the order is kept |
| `service-worker` | app image | Kafka consumer group `service-cockpit`: writes the service team's work list and event log to Postgres (ignores `demo-check` test traffic) |
| `service-cockpit` | app image | Streamlit on :8502 for the service team: master-data changes (before, after and event trail), callbacks, security hints, saved objection drafts, live event feed, waiting outbox events |

## One message

```mermaid
sequenceDiagram
    participant UI as Streamlit
    participant API as FastAPI ChatService
    participant G as LangGraph
    participant M as Models (OpenRouter)
    participant T as Tools / Postgres
    participant K as Outbox (then Kafka)
    UI->>API: POST /chat (session, person, message, document_id)
    API->>API: 429 per IP / 404 / 403 foreign profile / 429 per person
    API->>G: astream(updates + custom, subgraphs)
    G->>K: customer.message.received (no text)
    G->>G: validate_input (empty, > 2,000 chars, control chars)
    G->>G: safety rules (injection, foreign number block; crisis term = hint only)
    G->>M: safety classifier (PRIVATE_DATA, gets the crisis hint, decides)
    G->>M: route_intent (PRIVATE_DATA) + sticky rule
    G->>M: use-case subgraph (tool agent / RAG)
    G->>T: tools via ToolRegistry (validated, timed out, audited)
    G-->>API: step lines (NDJSON) incl. RAG info steps
    G->>K: assistant.response.sent
    API-->>UI: final ChatResponse (answer, sources, tool results, steps, usage)
```

**Crisis terms are a signal, not a verdict.** Words like „Brustschmerz“ or „keinen Ausweg“ also
appear in normal questions („Zeig mir meine Arztbesuche wegen Brustschmerzen“). A rule hit
therefore does not block: the classifier gets a `<rule_hint>` and decides. If it sees a crisis,
the fixed crisis text is the answer. If not, the question is answered and `finalize` puts a
short help line (112, Telefonseelsorge, 116 117) above the answer (`security.crisis.hint_shown`).
If the classifier fails while a crisis term is present, the app fails safe and shows the crisis
text (`source: rule_fallback`).

Side effects (callback request, saving an objection draft, changing master data) never run in the tool agent:
the proposed call becomes a `PendingAction`, `prepare_confirmation` emits
`action.confirmation.requested`, `await_confirmation` calls `interrupt()`, and
`POST /chat/confirm` resumes the graph with `Command(resume=…)`. The tool then runs with
`idempotency_key = confirmation_id` through `confirmed_write`: one database transaction holds
the idempotency check, the change and its outbox events. If the outbox cannot be written,
everything rolls back, and later events do not point to the rolled-back ones. A Kafka outage
does not affect the write.

The master-data flow has fixed steps; the model only extracts what the person wrote. Before
saving, `update_master_data` locks the person's row and checks that the stored value is still
the one the person saw (`stale_value` otherwise). It then writes the new value, the history
entry and both domain events.

## Packages

| Package | Responsibility |
|---|---|
| `app_settings` | `Settings` (pydantic-settings, `.env`) |
| `domain` | Pure models and rules: benefits grouping, deadline calculator, care slots and next steps, notice data, master-data rules, texts (`locales/de.json`) |
| `event_contracts` | `EventEnvelope`, topics, `EventContext` (causation chain), Kafka / in-memory publishers, `emit`, German event texts |
| `model_gateway` | Model roles, registry, `ModelGateway` (usage, error mapping, capture for tests), `ModelPolicy`, private-route probe, embeddings |
| `tool_contracts` | `ToolSpec`, `ToolResult`, `ToolRegistry`, tool input/output models |
| `data_access` | SQLAlchemy models, repositories, outbox publisher |
| `security` | Input/upload validation, safety rules, cloud data filter, rate limiter |
| `rag` | Chunking, Chroma store, ingest plan, RRF fusion, citation check, RAG subgraph |
| `agent_graphs` | Main graph, nodes, use-case subgraphs, tool agent, confirmation, tool implementations, prompts |
| `observability` | structlog JSON logs with redaction |
| `apps/orchestrator_api` | FastAPI routes, `ChatService`, contracts, production wiring |
| `apps/streamlit_ui` | UI, API client, views, export |
| `apps/outbox_worker` | Publishes the outbox to Kafka |
| `apps/service_worker` | Builds the cockpit's read model from Kafka |
| `apps/service_cockpit` | Streamlit app for the service team |

## Model policy

| Use case | Purposes → role | Tools |
|---|---|---|
| Orchestration | route, safety → `PRIVATE_DATA` | – |
| Benefit history | answer, extract → `PRIVATE_DATA` | `get_benefit_history` |
| Notice and objection | answer, extract, reasons, all RAG steps → `PRIVATE_DATA` | `extract_notice_content`, `calculate_deadline`, `search_legal_knowledge`, `create_objection_draft` (confirmed) |
| Care guidance | care_collect, rag_contextualize/translate/grade → `CLOUD_STANDARD`; rag_answer → `CLOUD_REASONING`; answer (callback agent) → `PRIVATE_DATA` | `search_verified_health_information`, `find_contact_point`, `request_callback` (confirmed) |
| Master data | answer, extract → `PRIVATE_DATA` | `get_insured_profile`, `validate_master_data_change`, `update_master_data` (confirmed) |

Cloud roles only ever receive the care slot values (filtered by `cloud_fields`) and text
scrubbed of name, insurance number, birth date and phone. Benefit, diagnosis, notice and master
data reach `PRIVATE_DATA` only. `care_message_ids` is an allow-list: cloud roles only see
messages that were routed to care. Streets that a person moved away from stay masked, too.

## Events

Topics: `customer-interactions`, `agent-decisions`, `tool-executions`, `domain-events`,
`security-events`, `dead-letter-events` (created, still unused). Every event carries
`correlation_id` (one per user message; kept across a confirmation) and `causation_id`
(the previous event of the chain). Message texts, prompts and benefit details are never
published; payloads carry counts, ids and codes. The same applies to confirmation texts and
master-data values: `master_data.changed` carries `change_id`, `field` and `changed_parts`.

## Phase 2 decisions

1. **All API events use the outbox**, not only those of writing tools. A Kafka outage neither
   delays the chat nor loses the start of the trail.
2. **No master-data values in Kafka.** This deliberately differs from story 7. The values
   are in `master_data_history`, and the cockpit finds them by `change_id`.
3. **The insurance status cannot be changed in the chat**, because every change needs proof.
4. **A simplified postal code table** derives the federal state, which the callback flow needs.
5. **Profile memory (open) starts without ChromaDB.** Nothing reads it yet, and embeddings do
   not use zero data retention.
6. **The cockpit reads the number of waiting outbox events from PostgreSQL**, because Kafka
   cannot report it during an outage. It contains no personal data.
