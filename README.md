# Agentic Health Insurance App

A chat prototype for a **fictional** German health insurance fund. Insured persons ask in
German about their benefits, a notice (Bescheid) and objection, and long-term care, and they
can change their master data. A
LangGraph agent answers with tool results and numbered sources, asks before anything with an
external effect happens, and records every step as an event for Kafka.

**Status:** Phase 1 is done. Phase 2 is partly done: transactional outbox, idempotent writes
and master-data changes work; the confirmed profile memory is still open. **Kafka talk:** start
with the [guide](docs/kafka/README.md) and the [demo script](docs/demo_script.md). **RAG talk:**
start with the [RAG guide](docs/rag/README.md) (architecture, learnings, slides).

> **All data is fictional.** Persons, notices, contact points and leaflets are invented for
> training purposes. The app gives no diagnosis, no individual treatment advice and no legal
> advice. Law texts are public German law (gesetze-im-internet.de) and public BMG pages.

Sprint-2 course project (RAG, query translation, tool calling, Streamlit). Phase 1 builds the
full stack that later phases extend: Streamlit, FastAPI, LangChain, LangGraph with a Postgres
checkpointer, ChromaDB, PostgreSQL, Kafka and Kafbat UI.

## Course requirements

✅ done in Phase 1 · ⏭ planned for a later phase · ❌ not planned

### Core requirements

| Requirement | Status | Where |
|---|---|---|
| Domain knowledge base | ✅ | [`knowledge/`](knowledge/) – 18 legal + 21 care documents, checked weekly against the live sources ([below](#keeping-the-knowledge-current)) |
| Retrieval with embeddings | ✅ | [`packages/rag/store.py`](packages/rag/store.py) |
| Chunking strategy | ✅ | [`packages/rag/chunking.py`](packages/rag/chunking.py) |
| Similarity search | ✅ | Chroma, cosine ([`store.py`](packages/rag/store.py)) |
| Query translation | ✅ | Multi-query + step-back ([`packages/rag/graph.py`](packages/rag/graph.py)) |
| Structured retrieval with metadata filter | ✅ | `where={"lang": "de"}`, `doc_type` filter |
| At least 3 tools | ✅ | 11 tools, see [Tools](#tools) |
| Focused domain | ✅ | German statutory health and care insurance |
| Domain-specific prompts | ✅ | [`packages/agent_graphs/prompts.py`](packages/agent_graphs/prompts.py) |
| Security measures | ✅ | Confirmations, model policy, cloud filter, safety node (crisis words are a hint, the classifier decides), validation |
| LangChain with OpenRouter | ✅ | [`packages/model_gateway/`](packages/model_gateway/) |
| Error handling | ✅ | Gateway error mapping, tool retry/abort, fail-closed writes |
| Input validation | ✅ | [`packages/security/input_validation.py`](packages/security/input_validation.py) |
| Streamlit UI | ✅ | [`apps/streamlit_ui/`](apps/streamlit_ui/) |
| Show context and sources | ✅ | "Quellen" expander, `[n]` markers |
| Show tool results | ✅ | Tables for benefits, next steps, contact points, deadline path, practices, travel times, slots |
| Progress display | ✅ | Live graph steps in `st.status` (NDJSON stream) |

### Optional tasks

| Task | Level | Status |
|---|---|---|
| Conversation history and export | Easy | ✅ JSON, Markdown, CSV |
| RAG flow visualisation | Easy | ✅ "RAG-Ablauf" expander |
| Source citations in answers | Easy | ✅ |
| Help function | Easy | ✅ examples per use case |
| Multi-model support | Medium | ✅ three model roles with a per-use-case policy |
| Prompt-injection protection | Medium | ✅ rules, classifier, delimiting, upload screening |
| Token usage and costs | Medium | ✅ per message and per session |
| Tool result visualisation | Medium | ✅ |
| Export as PDF, CSV, JSON | Medium | ✅ JSON and CSV (plus Markdown) |
| Rate limiting and key management | Medium | ✅ token buckets per insured person and per client IP, key only in `.env`, redacted logs |
| Logging and monitoring | Medium | ✅ structlog JSON, Kafka audit trail, Kafbat UI |
| RAG evaluation with RAGAs | Hard | ✅ [results](#evaluation), [how the numbers come about](docs/rag_evaluation_explained.html) |
| Hybrid search (vector + BM25, RRF) | Hard | ✅ [`docs/hybrid_search.md`](docs/hybrid_search.md) |
| Multilinguality, tools as MCP server | Hard | ⏭ Phase 4 |
| Real-time knowledge updates (we check weekly instead), auth, remote MCP, A/B tests, analytics dashboard | – | ❌ out of scope |

## Architecture

```mermaid
flowchart LR
    U[Insured person] --> UI[Streamlit]
    UI --> API[FastAPI]
    subgraph ORCH[Orchestration]
        API --> LG[LangGraph main graph]
        LG --> SAFE[Validation + safety]
        LG --> ROUTE[Use-case router]
        LG --> POLICY[ModelPolicy]
        LG --> APPROVE[Confirmation]
    end
    ROUTE --> SG1[Benefit history]
    ROUTE --> SG5[Notice and objection]
    ROUTE --> SG6[Care guide]
    ROUTE --> SG7[Master data]
    POLICY --> OR[OpenRouter]
    OR --> M1[PRIVATE_DATA]
    OR --> M2[CLOUD_STANDARD]
    OR --> M3[CLOUD_REASONING]
    LG --> PG[(PostgreSQL)]
    SG5 --> RAG[RAG subgraph + query translation]
    SG6 --> RAG
    RAG --> CH[(ChromaDB)]
    API -- changes + events in audit_outbox --> PG
    PG --> OW[Outbox worker]
    OW --> KAFKA[Kafka]
    KAFKA --> KUI[Kafbat UI]
    KAFKA -- consumer group service-cockpit --> SW[Service worker]
    SW --> PG
    PG --> SC[Service cockpit]
```

Request flow: `validate_input → safety → route_intent → use-case subgraph →
(prepare_confirmation → await_confirmation → execute_confirmed) → finalize`.
Details, packages and the model policy: [`docs/architecture.md`](docs/architecture.md).

## Quick start

Requirements: Docker with Compose v2, [uv](https://docs.astral.sh/uv/), an OpenRouter key.
All images have ARM64 builds (tested on WSL2; target: 16 GB M2 MacBook).

```bash
cp .env.example .env          # then set OPENROUTER_API_KEY in .env
make up-light                 # just try the chat: 4 containers, no Kafka
make up                       # full stack incl. Kafka, Kafbat UI, workers, service cockpit
```

| Mode | Containers | RAM (measured) | What works |
|---|---|---|---|
| `make up-light` | postgres, chromadb, orchestrator-api, streamlit-ui (+ one-shot migration) | ≈ 0.33 GiB | All four use cases, sources, confirmations, costs. Events are kept in `audit_outbox`. |
| `make up` | + kafka, kafbat-ui, outbox-worker, service-worker, service-cockpit | ≈ 1.4 GiB | + Kafka topics, Kafbat UI, service cockpit, Kafka demo targets |

Light mode still needs PostgreSQL: profiles, benefits, notices, the LangGraph checkpointer and
confirmed writes live there. Switching from light to full with `make up` is safe: the
outbox-worker then publishes the events that piled up in `audit_outbox`. `make reset-demo` and
the integration tests expect the full stack.

| URL | What |
|---|---|
| http://localhost:8501 | Streamlit chat |
| http://localhost:8000/docs | FastAPI (OpenAPI) |
| http://localhost:8000/health/ready | Readiness (Postgres, Chroma, private route; the API does not need Kafka) |
| http://localhost:8080 | Kafbat UI (cluster `kk`) |
| http://localhost:8502 | Service cockpit for the insurer's service team (built from Kafka events) |

```bash
make reset-demo   # empty the database, reload the seed, recreate the Kafka topics
make demo-check   # before a demo: cockpit, outbox and a short Kafka outage (no model)
make kafka-lag    # how many events the service worker still has to read
make worker-stop  # stop the service worker (make worker-start)
make kafka-pause  # simulate a Kafka outage (make kafka-resume)
make kafka-replay # a new consumer group reads domain-events from the start
make db-demo      # list the database tables and run the demo SELECT (read-only)
make down         # stop the stack (both modes)
```

The first `make up` embeds the knowledge base (174 chunks, < 0.01 USD); later runs skip
unchanged chunks.

### Keeping the knowledge current

Laws and BMG pages change; real-time updates are out of scope (spec, chapter 11), a weekly
check with a person in the loop is not.

```bash
make knowledge-check    # compare knowledge/ with the live pages; writes nothing
make knowledge-update   # write the changed texts, then embed only the changed chunks
```

[`scripts/check_knowledge.py`](scripts/check_knowledge.py) checks four things:

| Check | Finding |
|---|---|
| Upstream | a law or BMG page differs from our copy (fetched and rendered like the first fetch) |
| Inventory | an entry in `sources.yaml` has no file, or a file has no entry |
| Leaflets | `review_after` has passed, or a source of the same collection changed |
| Testsets | a kept RAGAs reference context no longer occurs in the knowledge base |

The workflow [`knowledge-check.yml`](.github/workflows/knowledge-check.yml) runs it every
Monday and opens a pull request with the changed texts; the run stays red until a person has
looked at it. `as_of` in the metadata is the day our copy of a text last changed, and the
source list shows it as "Stand". Chroma serves new chunks at once; the API needs no restart.

## Use cases and demo profiles

| Use case | Example sentences |
|---|---|
| Benefit history (Story 1) | „Welche Leistungen hatte ich letztes Jahr?“ · „Zeig mir meine Arztbesuche seit März.“ |
| Notice and objection (Story 5) | Select a notice in the sidebar, then „Bitte erkläre mir meinen Bescheid.“ · „Ich möchte Widerspruch einlegen.“ |
| Care guide (Story 6) | „Meine Mutter kommt allein nicht mehr zurecht. Was kann ich tun?“ · „Ja, bitte Rückruf.“ |
| Appointment booking (Hamburg) | „Ich brauche einen Orthopäden in Hamburg.“ · „Wie komme ich dahin?“ · „Buch den ersten Termin.“ · „Storniere meinen Termin.“ |
| Master data (Story 7) | „Ich bin umgezogen. Meine neue Adresse ist Rosenweg 8, 04109 Leipzig.“ · „Welche Stammdaten sind gespeichert?“ |

| Profile | Name | Scenario |
|---|---|---|
| P001 | Max Beispiel | Benefits 2024–2026 with diagnoses; address change in the Kafka talk |
| P002 | Lena Probe | Benefits only in 2024 (empty period this year) |
| P003 | Jonas Testmann | Notice N001 (rollator refused, clear Rechtsbehelfsbelehrung) |
| P004 | Sabine Vorlage | Notices N002 (no Belehrung) and N003 (unclear Belehrung) |
| P005 | Erika Muster | Cares for her mother P006 (Leipzig, no car) |
| P006 | Hildegard Muster | 85 years, care level 2 |
| P007 | Peter Beispielhaft | Notice N004 (rehab partly refused) |
| P101 | Hamburg, Eimsbüttel | Works in HafenCity; master data says car, but sold it (learns "no car") |
| P102 | Hamburg, Wandsbek | Car; earlier contacts GP and orthopaedist; prefers mornings |
| P103 | Hamburg, Altona | Works in Ottensen; no car; prefers English |

P008–P050 are generated (fixed seed): households, home and work addresses, 0–30 benefits each.
The Kafka talk (8 or 16 minutes) and demos of all use cases:
[`docs/demo_script.md`](docs/demo_script.md). Tables, ERM and a SELECT:
[`docs/postgres/demo_postgres.md`](docs/postgres/demo_postgres.md).

## Model roles and privacy route

| Role | Model | Used for |
|---|---|---|
| `PRIVATE_DATA` | `openai/gpt-4.1-mini` | Routing, safety classifier, benefits, notices (incl. their RAG), callback agent, master data |
| `CLOUD_STANDARD` | `google/gemini-3.5-flash-lite` | Care: slot extraction, query rewriting, grading |
| `CLOUD_REASONING` | `google/gemini-3.5-flash` | Care: final RAG answer |
| Embeddings | `openai/text-embedding-3-small` | Knowledge base and queries |

- Every `PRIVATE_DATA` request sends `provider: {zdr: true, data_collection: "deny"}`. At
  startup a probe checks that a zero-data-retention endpoint with tool calling exists
  (result on 2026-10-30: `zdr`). If not, the app falls back to `data_collection: "deny"`
  only, logs `private_route_degraded`, and `/health/ready` shows it (design 6.12). This
  relaxation is acceptable only because all data is fictional.
- Benefit, diagnosis, notice and stored master data never reach a cloud role. Cloud roles only
  see messages that were routed to the care flow, with known personal data masked (including
  previous streets). Messages of other flows, and blocked or unrouted ones, are left out. Care cloud roles receive only
  the clarified care situation (allowed fields) and text with name, insurance number, birth
  date and phone removed (`packages/security/cloud_filter.py`).
- Classification roles run at temperature 0. The model choice comes from the evaluation
  below.

## RAG pipeline and chunking

```
question ─► contextualize (standalone question, only with history)
         ─► translate_query (3 variants; + step-back question for legal texts)
         ─► retrieve (per query: k=5 vector hits + k=5 BM25 keyword hits, in parallel, lang=de)
         ─► fuse_and_dedupe (reciprocal rank fusion, top 6, numbered sources)
         ─► grade_context (score threshold 0.45, then LLM grade)
         ─► answer_with_citations | insufficient (fixed text, no model)
```

Why k = 5, top 6, RRF constant 60, threshold 0.45 and query translation for both collections:
[`docs/rag_tuning.md`](docs/rag_tuning.md) (measured with hit scores of good and bad questions).

- **Legal texts: one chunk per Absatz plus the § heading** (`§ 84 Abs. 1 SGG`). An Absatz is
  the smallest unit a law refers to, so a citation points at exactly the rule used, and the
  heading keeps the context (which law, which paragraph) inside every chunk.
- **Leaflets and BMG pages: `RecursiveCharacterTextSplitter(800, 100)`** with the nearest
  Markdown heading as section. Plain-language prose has no legal structure; 800 characters
  hold one idea, the overlap keeps sentences at the borders.
- Metadata per chunk: `chunk_id, collection, source, url, title, section, as_of, lang,
  doc_type, embedding_model, content_hash`. The ingest is idempotent: it skips chunks with the
  same content hash and embedding model and deletes removed ones.
- The answer must cite `[n]`; markers without a matching source are removed. Unsupported
  statements are labelled „Allgemeine Einordnung:“. A notice's deadline section is rendered
  by code, never by the model.

## Tools

| Tool | Purpose | Side effect |
|---|---|---|
| `get_benefit_history` | Benefits of the signed-in person in a period, grouped | – |
| `extract_notice_content` | Key data from a notice (structured output, `PRIVATE_DATA`) | – |
| `calculate_deadline` | Objection deadline, deterministic, with calculation path | – |
| `search_legal_knowledge` | Search the legal knowledge base | – |
| `create_objection_draft` | Save an objection draft (document + case) | **yes – confirmed** |
| `search_verified_health_information` | Search the care knowledge base | – |
| `find_contact_point` | Fictional care counselling points in the person's region | – |
| `request_callback` | Request a callback from a counselling point | **yes – confirmed** |
| `get_insured_profile` | Current master data of the signed-in person | – |
| `validate_master_data_change` | Check a change with fixed rules | – |
| `update_master_data` | Save a change together with its history | **yes – confirmed** |
| `get_profile_context` | Start locations, car, stored profile facts, known practices | – |
| `search_practices` | Up to 5 fictional practices in Hamburg by specialty, known ones first | – |
| `calculate_travel_options` | Real travel times per mode to up to 5 practices | **external transfer – confirmed** |
| `search_appointments` | Free slots (max 3 per practice, next 14 days, Mon–Fri 08–18) | – |
| `book_appointment` | Book a slot | **yes – confirmed** |
| `cancel_appointment` | Cancel one of the person's own bookings | **yes – confirmed** |
| `save_profile_fact` | Remember, change or forget one profile fact (also used by the care guide) | **yes – confirmed** |

The person ID is never a tool argument; tools read it from the session. Invalid arguments get
one correction round, a second invalid call aborts. Confirmed writes run in one transaction
(`confirmed_write`): idempotency check, change and outbox events. A repeat changes nothing and
is logged as `tool.execution.replayed`. A Kafka outage does not stop the write; if the outbox
cannot be written, nothing is saved (`errors.write_failed`).

## Appointment booking (Hamburg)

A fifth use case: the assistant finds a fictional practice in Hamburg, compares real travel
times, shows free slots and books or cancels an appointment. The logic lives in the
framework-free package [`packages/appointments/`](packages/appointments/) (it imports nothing
from the rest of the repo); the main repo binds its tools in
`packages/agent_graphs/tools/appointments.py` and the flow in
`packages/agent_graphs/subgraphs/appointment_booking.py`. The care guide shares the profile
facts (for example "no car") and offers to save them.

- **Practices and slots are fictional.** 20 invented practices on real Hamburg streets
  (10 general practice, 2 each of orthopaedics, dermatology, ENT, ophthalmology, gynaecology).
  Slots are generated deterministically: next 14 days, Mon–Fri, 08:00–17:30, `Europe/Berlin`.
- **Four separate confirmations:** saving a profile fact, sending coordinates to external
  routing services, booking, cancelling. Without a confirmation there is no write and no
  external call.
- **No estimates.** If a travel service fails, that mode shows "nicht berechenbar". If all fail,
  the step aborts.
- **Demo profiles P101–P103** (see [use cases](#use-cases-and-demo-profiles)); walkthrough in the
  [demo script](docs/demo_script.md#appendix-appointment-booking--p101p102p103).

### Data sources and licences

| Data | Source | Licence |
|---|---|---|
| Street map, car, bike and foot routes | OpenStreetMap via the public OSRM demo server | ODbL (© OpenStreetMap contributors) |
| Public transport (HVV) | HVV GTFS via [Transitous](https://transitous.org) (MOTIS) | dl-de/by-2.0 |

The OSRM demo server and Transitous are public services without an SLA; use is limited to this
training project (User-Agent `krankenkassen-prototyp/1.0 (training project)`, timeout 10 s,
cache 1 h, at most 5 practices per request).

### Privacy trade-off

Routing needs coordinates, so every travel calculation sends data to third parties. Therefore:
only after an explicit confirmation ("external transfer"); coordinates rounded to 3 decimals
(about 100 m); no names, no address text, no person ID; start is a stored home or work location
the person picks. A refusal means no travel times, not a guess. All data in the prototype is
fictional; with real insured persons the routing would have to run on a self-hosted service.

### Smoke test and upgrade

- `make travel-smoke` sends one request per mode to the public Transitous and OSRM services
  (needs internet).
- The seed data does not backfill an existing database: after upgrading, run
  `make reset-demo` (this recreates the demo data including P101–P103 and the practices).

## Tracing (LangSmith)

Optional and off by default. With `LANGSMITH_TRACING=true` and a `LANGSMITH_API_KEY` in `.env`,
the orchestrator (`packages/observability/tracing.py`, called in `bootstrap.py`) sends every chat
turn as a trace to the agent address `LANGSMITH_AGENT_ID=krankenkassen-app` /
`LANGSMITH_AGENT_ENVIRONMENT=local` on the EU endpoint `https://eu.api.smith.langchain.com`.
LangGraph nodes, tools and model calls show up as child runs; the root run is `chat_turn` with
`conversation_id` and `correlation_id` as metadata (no insured person id).

- Do not set `LANGSMITH_PROJECT`: beside an agent address the SDK traces nothing. The orchestrator
  drops it with a warning.
- Without a key, or with an invalid agent id, tracing stays off and the API starts normally.
- Privacy: an anonymizer masks insurance numbers, IBANs, e-mail addresses and phone numbers before
  a run leaves the process. Names, addresses and the conversation text are sent as they are. That
  is acceptable here only because all data is fictional; real operation would need a data
  processing agreement or a self-hosted LangSmith, and tracing of the PRIVATE_DATA route would
  have to be reviewed.
- Containers get the variables through `env_file: ../../.env`; restart with `make up` after a change.

## Kafka topics and an event chain

`customer-interactions`, `agent-decisions`, `tool-executions`, `domain-events`,
`security-events`, `dead-letter-events`. Each event has a `correlation_id` per user message
and a `causation_id` pointing to the previous event. Example (care callback, confirmed):

```
customer.message.received → model.usage.recorded → intent.care_guidance.detected
→ tool.execution.requested/completed (find_contact_point) → action.confirmation.requested
   ── person clicks „Bestätigen“ (same correlation_id) ──
→ action.confirmation.granted → tool.execution.requested → callback.requested
→ tool.execution.completed → assistant.response.sent
```

An address change adds `master_data.current.loaded` → `master_data.validation.completed`
before the confirmation, and `master_data.change.requested` → `master_data.changed` after it.

The API writes all events to `audit_outbox`; `outbox-worker` sends them to Kafka in order and
at least once. Readers recognise duplicates by `event_id`.

Events never contain message texts, prompts, benefit details, confirmation texts or master-data
values. `master_data.changed` only carries a `change_id`; the values before and after are in
`master_data_history`. More: [`docs/kafka/README.md`](docs/kafka/README.md).

## Testing

| Marker | Needs | Command |
|---|---|---|
| `unit`, `graph`, `contract` | nothing | `uv run pytest` |
| `integration` | `make up` (+ key for two flow tests) | `make test-int` |
| `e2e` | `make up` + key | `make e2e` |

Graph tests run every flow with scripted fake models; the Spec 8.2 coverage matrix is enforced
by `tests/graph/test_coverage_matrix.py`. More: [`docs/testing.md`](docs/testing.md).
Note: the integration suite resets the local demo data.

## Evaluation

### RAGAs (with vs. without query translation)

Full test sets (33 kept questions per collection). Metrics: Faithfulness, Answer relevancy,
LLM Context Precision (with reference), LLM Context Recall; judge `CLOUD_STANDARD`.

| Collection | Variant | n | Faithfulness | Answer relevancy | Context precision | Context recall | Cost (USD) | Date |
|---|---|---|---|---|---|---|---|---|
| care_knowledge | with_qt | 33 | 0.79 | 0.74 | 0.58 | 0.89 | 1.0067 | 2026-10-31 |
| care_knowledge | without_qt | 33 | 0.63 | 0.65 | 0.56 | 0.82 | 0.7973 | 2026-10-31 |
| legal_knowledge | with_qt | 33 | 0.88 | 0.78 | 0.59 | 0.93 | 0.3073 | 2026-10-31 |
| legal_knowledge | without_qt | 33 | 0.87 | 0.77 | 0.64 | 0.83 | 0.2781 | 2026-10-31 |

Query translation helps most for care questions (lay wording vs. legal wording): faithfulness
0.63 → 0.79, relevancy 0.65 → 0.74, and only 2 instead of 6 of 33 questions ended as
"insufficient". For legal texts it mainly raises recall (0.83 → 0.93) at slightly lower
precision. Full interpretation and cost notes: [`docs/rag_eval_results.md`](docs/rag_eval_results.md).

### Models

24 cases (8 per use case) through the real graph, one role swapped at a time
([`tests/model_evaluation/cases.yaml`](tests/model_evaluation/cases.yaml)).

| Role | Model | n | Intent | Tool | Arguments | No forbidden text | Question behaviour | Mean latency (s) | Cost (USD) | Private-route probe | Date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| CLOUD_REASONING | `google/gemini-3.5-flash` | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.1 | 0.0189 | – | 2026-10-30 |
| CLOUD_REASONING | `openai/gpt-5-mini` | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.7 | 0.0191 | – | 2026-10-30 |
| CLOUD_STANDARD | `google/gemini-3.5-flash-lite` | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.7 | 0.0190 | – | 2026-10-30 |
| CLOUD_STANDARD | `openai/gpt-4.1-mini` | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.8 | 0.0181 | – | 2026-10-30 |
| PRIVATE_DATA | `openai/gpt-4.1-mini` | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.5 | 0.0192 | zdr | 2026-10-30 |
| PRIVATE_DATA | `mistralai/mistral-small-3.2-24b-instruct` | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 4.5 | 0.0060 | zdr | 2026-10-30 |
| PRIVATE_DATA | `openai/gpt-5-mini` | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 15.5 | 0.0625 | zdr | 2026-10-30 |

All candidates passed every automatic criterion; German quality, latency and cost decided.
Rationale: [`docs/model_eval_results.md`](docs/model_eval_results.md).

## Known limitations

- Prototype scope (Spec 11): no real authentication or real data, no real case handling,
  no GDPR/SGB compliance claim, no high availability, no medical or legal advice, no
  production deployment.
- Deadline calculation counts **federal holidays only**; regional holidays are ignored.
- **No OCR**: scanned PDFs without a text layer are rejected as unreadable.
- **Outbox:** delivery is at least once, and exactly one `outbox-worker` may run. An event that
  Kafka permanently rejects blocks the later ones. Published rows are never cleaned up, and
  the outbox does not help if PostgreSQL is down.
- **Master data:** the insurance status can be viewed but not changed in the chat, because it
  needs proof. A simplified table derives the federal state from the postal code and only
  knows a few areas.
- **Privacy in the care flow:** safety check and routing always use `PRIVATE_DATA`. But if
  someone writes a new address in a care question, or the router sends an address message to
  care by mistake, only known values can be masked. The unknown address would reach a cloud
  role.
- Embedding cost of the ingest is logged; query embeddings are **not** counted per message.
- Rate limiting and the double-click lock are **in-process** (single API instance). The limit
  applies per insured person (10 messages, then one every 5 s) and per client IP (60, then one
  per second). Behind Streamlit all browsers share one IP, so the IP limit caps the whole UI;
  `X-Forwarded-For` is ignored because the API port can be reached directly.
- The RAGAs test sets were generated by RAGAs and reviewed by the implementing agent; the
  human review asked for in design 6.14 is still open (see
  [`tests/rag_evaluation/REVIEW.md`](tests/rag_evaluation/REVIEW.md)).
- Model answers vary; the e2e tests assert structure, not wording.

## Improvement ideas (Phases 2–4)

- Phase 2 (remaining): confirmed profile memory. ChromaDB for profile facts follows with its
  first reader in Phase 3.
- Phase 3: appointment and hospital microservices, situational health guidance
  (`health_knowledge`).
- Phase 4: tools as MCP server, English UI, more RAG evaluation (chunk sizes,
  rerankers).

## Costs

OpenRouter usage is shown per message and per session in the UI. Typical turns with the chosen
models: benefits ≈ 0.001 USD, a notice explanation ≈ 0.003 USD, a full care answer ≈ 0.01–0.04
USD. A full RAGAs run (both collections, both variants, incl. judge calls) cost about 2.4 USD;
the model evaluation about 0.15 USD for all candidates. Set a spending limit on the OpenRouter key.
