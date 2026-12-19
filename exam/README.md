# Appointments Hamburg: an agent that books doctor's appointments with real travel times

A LangGraph agent with a Streamlit UI. A person tells it which kind of doctor they need, in
German or English. The agent finds fictional practices in Hamburg and compares real travel
times by public transport, car, bike and on foot. It shows free slots and books or cancels an
appointment (simulated). It remembers what it learns about the person ("I don't have a car
anymore") only after the person agrees, and it uses that knowledge in the next conversation.

> **All data is fictional.** The 20 practices, the three demo persons and all slots are
> invented; the practices sit on real Hamburg streets. Only the travel times are real: they come
> from public routing services (see [Data sources and licences](#data-sources-and-licences)).

This repository is a standalone export of the appointment use case of a larger prototype (a
health insurance assistant). `EXPORTED_FROM` names the source commit.

## Contents

- [Quick start](#quick-start)
- [1. Agent purpose](#1-agent-purpose)
- [2. Core functionality](#2-core-functionality)
- [3. User interface](#3-user-interface)
- [4. Technical implementation](#4-technical-implementation)
- [5. Documentation: use cases and decisions](#5-documentation-use-cases-and-decisions)
- [Optional tasks](#optional-tasks)
- [Evaluation](#evaluation)
- [Limitations and ideas for improvement](#limitations-and-ideas-for-improvement)
- [Data sources and licences](#data-sources-and-licences)
- [Repository layout and tests](#repository-layout-and-tests)

## Quick start

Requirements: Python 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env      # put your OPENROUTER_API_KEY into .env
make run                  # = uv run streamlit run apps/appointment_lite/app.py
```

Open <http://localhost:8501>. The first start creates `data/app.db` (SQLite) and seeds the
demo data. Without `OPENROUTER_API_KEY` the app still starts and shows a hint instead of
answering. LangSmith tracing is optional (see [Observability](#observability)).

| Command | What it does |
|---|---|
| `make run` | Starts the Streamlit app |
| `make test` | Offline test suite (no network, no model calls) |
| `make lint` | `ruff check .` |
| `make travel-smoke` | One request per mode against the public Transitous and OSRM services |
| `make appointment-eval` | Tool-call evaluation DE/EN against a real model (costs a few cents) |
| `make llm-critique` | Lets a model of another family critique the app |

## 1. Agent purpose

**Problem.** Finding a doctor's appointment means comparing several things at once: which
practices exist for the specialty, which ones the person already knows, how long the trip
takes from home or from work with the transport they actually have, and which slots are
free. Booking portals show slots but not the real door-to-door travel time by bus and train,
and they forget that the person sold their car last month.

**Target users.** Insured persons of a (fictional) health insurer in Hamburg, in German or
English. The owner of the project uses it in German; the review takes place in English, so
both languages work equally.

**Why an agent helps.** The flow is not fixed. Depending on the person the agent has to ask
whether they start from home or work, skip the car, prefer known practices, offer to remember
a new fact or offer alternatives when a slot was just taken. A model that decides which tool
to call next handles this variable dialogue; the steps that must never go wrong (confirmations,
the person's identity, data sent outside) are enforced in code, not in the prompt.

## 2. Core functionality

**Main flow:** search practices → real travel times → free slots → confirm → book
(idempotent) → cancel.

- **Seven tools** ([`packages/appointments/tools.py`](packages/appointments/tools.py)):

  | Tool | Purpose | Confirmation |
  |---|---|---|
  | `get_profile_context` | Start locations (home/work), car, stored profile facts, known practices | – |
  | `search_practices` | Up to 5 practices for a specialty, optionally by language or accessibility; known ones first, then the nearest (straight-line distance, computed locally) | – |
  | `calculate_travel_options` | Real travel times from home or work to up to 5 practices per mode | **external data transfer**, once per conversation and start location |
  | `search_appointments` | Free slots (max 3 per practice, next 14 days, Mon–Fri 08:00–18:00) | – |
  | `book_appointment` | Books a slot, idempotent | **booking** |
  | `cancel_appointment` | Cancels one of the person's own bookings | **cancellation** |
  | `save_profile_fact` | Remembers, changes or forgets one profile fact | **saving a fact**, per fact |

- **Four separate confirmations.** Without a "Yes" there is no write and no external call.
  The confirmation text is a fixed template in the current language (for a booking: practice,
  time, start, mode, travel time and which data would go to the practice, simulated).
- **Real travel times, never an estimate.** Public transport via Transitous (HVV timetables),
  car, bike and foot via OSRM. A failed mode is shown as "not computable"; if all modes fail,
  the step stops and the agent offers to try later or to search without travel times.
- **Memory.** Short-term: the conversation is checkpointed per thread. Long-term: profile
  facts from a fixed whitelist (`has_car`, `preferred_mode`, `preferred_start`,
  `preferred_time_of_day`, `max_travel_minutes`, `preferred_language`, `needs_accessibility`,
  `preferred_contact_time`), each saved only with consent, with full history. A valid fact
  beats the master data (P101's master data says "car", but she sold it).
- **Language.** The answer language is chosen per message: the language of the current input
  wins; for an unclear input ("ok", "10:30") the last clear input counts, then the stored fact
  `preferred_language`, then German. Detection is deterministic (stdlib word lists, no model
  call, [`packages/appointments/language.py`](packages/appointments/language.py)).

**Demo persons** (fictional, chosen in the sidebar):

| ID | Name | Home | Work | Particularity |
|---|---|---|---|---|
| P101 | Lena Brandt | Eimsbüttel | HafenCity | master data "car", but she sold it: learns "no car" in the chat |
| P102 | Jonas Petersen | Wandsbek | – | car; earlier visits to a GP and an orthopaedist; fact "prefers mornings" |
| P103 | Emma Clarke | Altona | Ottensen | no car; fact `preferred_language=en`; writes English |

## 3. User interface

Streamlit ([`apps/appointment_lite/app.py`](apps/appointment_lite/app.py), one file per page
under [`views/`](apps/appointment_lite/views/)). UI labels in English or German (sidebar
switch, default English); the answer language is decided by the agent as described above.

- **Sidebar (user area):** person, tone (formal / friendly / concise), UI language,
  navigation, "New conversation".
- **Chat:** answers, tool results as cards (practices, travel times, slots as tables;
  bookings and saved facts as success boxes), a confirmation dialog with Yes / No, cost and
  tokens under each answer, thumbs up / down per answer. While a confirmation is open the chat
  input is disabled.
- **What I remember:** current facts with source and date, history per fact, "Forget" (again
  with a confirmation).
- **My appointments:** all bookings, cancel button with a confirmation dialog.
- **Help:** six example sentences in each language; a click sends the sentence to the chat.
- **Developer settings** (a separate page, apart from the user pages): model, temperature,
  max tokens, one switch per tool, rating summary per model, total cost of the session,
  LangSmith toggle and status. Changing the person or any developer setting starts a new
  conversation thread.

## 4. Technical implementation

### Architecture

```mermaid
flowchart LR
    UI["Streamlit UI<br/>apps/appointment_lite/app.py + views/"] --> C["controller.py<br/>LiteEngine: one asyncio loop"]
    C --> G["LangGraph agent<br/>graph.py"]
    G -- "bind enabled tools" --> LLM["Chat model via OpenRouter<br/>llm.py"]
    G --> S["AppointmentService<br/>packages/appointments/service.py"]
    S --> DB[("SQLite data/app.db<br/>practices, slots, bookings,<br/>profile facts")]
    G -- "checkpoints" --> DB
    S --> T["travel.py<br/>cache 1 h"]
    T --> TR["Transitous (public transport)"]
    T --> OS["OSRM (car, bike, foot)"]
    G -. "optional traces" .-> LS["LangSmith (EU)"]
    UI --> FB[("feedback table<br/>feedback.py")]
```

- [`packages/appointments/`](packages/appointments/) holds the domain logic and is
  framework-free: it imports only the standard library, Pydantic, SQLAlchemy and httpx (a test
  checks this). Storage and travel are behind protocols
  ([`ports.py`](packages/appointments/ports.py)), so the same package runs in the larger
  prototype on Postgres and here on SQLite.
- [`apps/appointment_lite/`](apps/appointment_lite/) is the shell: graph, UI, settings,
  costs, feedback. [`controller.py`](apps/appointment_lite/controller.py) owns one long-lived
  asyncio loop in a background thread; every database and graph call from Streamlit goes
  through it, so the async SQLite checkpointer always stays on the loop that opened it.

### Agent type and function calling

The agent is a **tool-calling (ReAct-style) agent** built as an explicit LangGraph state
graph ([`graph.py`](apps/appointment_lite/graph.py)):

```
agent ──(tool calls?)──> prepare ──> confirm ──> tools ──> agent
  └──(no tool calls)──> END
```

1. **agent:** chooses the answer language, builds the English system prompt
   ([`prompts.py`](packages/appointments/prompts.py)) with tone and language, binds only the
   enabled tools as schema-only LangChain `StructuredTool`s (generated from the Pydantic
   argument models in `tools.py`) and calls the model. The model returns either text or tool
   calls (OpenAI function-calling format via OpenRouter).
2. **prepare:** validates each call (unknown or disabled tool, invalid arguments → an error
   code back to the model), and builds the confirmation requests with their fixed summaries.
   All database reads for the confirmations happen here, once.
3. **confirm:** for each confirmation it pauses the graph with `interrupt()`. The UI shows the
   summary; the answer resumes the graph with `Command(resume={"approve": ...})`. A rejection
   becomes a `rejected_by_user` tool result.
4. **tools:** runs only calls that were approved (or need no approval), with the arguments
   that were shown. Results go back as JSON tool messages; errors are short codes
   (`slot_taken`, `location_unknown`, `travel_unavailable`, …) that the model explains.

After 6 tool rounds for one user message the model must answer without tools. Compared with
other agent types: a fixed chain (prompt → answer) cannot ask follow-up questions or react to
`slot_taken`; a plan-and-execute agent would plan the whole flow up front although the next
step depends on each result; a multi-agent setup would add coordination without benefit for
seven tools. A single tool-calling agent with deterministic gates fits.

### Security

- **Input guard** before the model: empty input, more than 2000 characters and typical
  prompt-injection phrases (DE/EN) are refused with a notice; the model is not called.
- **Confirmation gates in the graph, not in the prompt.** Booking, cancellation, saving a fact
  and the external transfer pause for a human decision; the tools node refuses anything not
  approved (`not_confirmed`). Each answer belongs to exactly one shown confirmation, so a
  repeated click cannot approve the next one.
- **No person ID from the model.** No tool takes a person ID; the person comes from the
  session. Cancelling someone else's booking fails with `not_owner`.
- **Data minimisation for routing:** coordinates rounded to 3 decimals (about 100 m), no names,
  no address text, a neutral User-Agent, at most 5 practices per request, only after consent.
- **Developer and user areas are separate pages.** Model, sampling and tool switches live only
  on the developer page.
- **Tracing privacy:** an anonymizer masks insurance numbers, IBANs, e-mails and phone numbers
  before a trace leaves the app.

### Error handling and real-world usage

- Travel APIs: 10 s timeout, HTTP errors or no route → mode "not computable", never a number;
  all modes down → `travel_unavailable`. Results are cached for 1 hour per (start, destination,
  mode, hour).
- Booking is idempotent (the confirmation's call ID is the idempotency key); a slot taken in
  the meantime returns `slot_taken` and the agent offers the next free slots. A partial unique
  index prevents double bookings.
- Facts use optimistic concurrency: if a fact changed between confirmation and execution, the
  result is `stale_value` and nothing is overwritten.
- UI: a database error or timeout shows a localised notice instead of a traceback; a missing API
  key shows a hint.

### Observability

[`packages/observability/tracing.py`](packages/observability/tracing.py): LangSmith at the EU
endpoint with an agent address (`LANGSMITH_AGENT_ID` / `LANGSMITH_AGENT_ENVIRONMENT`). Off
unless `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` are set; it can also be toggled on the
developer page. LangGraph runs are traced automatically. Tracing errors never stop the chat.

### Libraries

LangGraph (graph, `interrupt`, `AsyncSqliteSaver`), LangChain OpenAI (`ChatOpenAI` against
OpenRouter), Streamlit, SQLAlchemy (async, aiosqlite), Pydantic / pydantic-settings, httpx,
LangSmith, structlog. Tests: pytest, pytest-asyncio, Streamlit `AppTest`, httpx
`MockTransport`.

## 5. Documentation: use cases and decisions

### Example dialogues

English, P103 (Emma Clarke):

1. "I need a GP in Hamburg who speaks English." → practices with `de, en`, in English.
2. "How do I get there from home?" → confirmation "external data transfer" → Yes → travel
   table without a car row (P103 has no car).
3. "Show me appointments next week in the afternoon." → free slots.
4. "Book the first one by public transport." → booking confirmation → Yes → booked; visible on
   "My appointments".
5. "Danke, bitte storniere den Termin wieder." → the answer and the cancellation confirmation
   come in German, because the current input wins over the stored language.

German, P101 (Lena Brandt):

1. „Ich brauche einen Termin beim Orthopäden. Ich habe übrigens kein Auto mehr.“ → the agent
   offers to remember "no car" → confirmation „Soll ich mir merken: Sie haben kein Auto?“ →
   Ja → the fact appears on "What I remember".
2. „Wie komme ich dahin?“ → the agent asks: home or work? „Von zu Hause.“ → transfer
   confirmation → travel times without a car row (the fact beats the master data).
3. „Buch den ersten Termin am Vormittag mit Bus und Bahn.“ → booking confirmation → booked.

P102 (Jonas Petersen): "Ich brauche einen Termin beim Orthopäden." → the practice he visited
before comes first; free slots are filtered to mornings because of his stored fact (unless he
asks for another time of day); travel times include the car.

### When prompting, RAG or an agent

- **Prompt engineering alone** suits tasks where all needed knowledge is in the model or the
  prompt (rewording, classification). Here it is not enough: practices, slots and travel times
  are live data, and bookings are side effects.
- **RAG** suits questions answered from a large body of text (policies, leaflets). This app
  answers from structured data (tables and APIs), which tools query exactly; there is no
  document corpus. RAG was therefore deliberately **not** used: it would add an embedding store
  and retrieval noise without improving any answer.
- **An agent with tools** fits because the next step depends on the last result (ask for the
  start, skip the car, offer alternatives) and because actions need confirmations.

### Key technical decisions

- **Function calling instead of a fixed flow,** but with deterministic gates: the model decides
  what to do next; the graph decides what may happen.
- **Fixed texts for confirmations and errors** (`packages/appointments/locales/de.json`,
  `en.json`), so what the person approves is never generated freely.
- **English system prompt** with the instruction to answer in the chosen language.
- **SQLite for everything** (data, checkpoints, feedback) in one file: one command to start,
  no server.
- **OpenRouter** gives one API for models of several vendors.

## Optional tasks

| Level | Task | Status | Where |
|---|---|---|---|
| Easy 1 | LLM critique (usability, security, prompts) | `google/gemini-3.5-flash` (another family than the default OpenAI model) critiqued README, prompt, graph and tools: 9 points. The builder's response names for each point what was done or why not; 3 prompt points were implemented | [`scripts/llm_critique.py`](scripts/llm_critique.py), [`docs/llm_critique.md`](docs/llm_critique.md) |
| Easy 2 | Personality | Tone formal / friendly / concise in the sidebar, changes the system prompt | [`packages/appointments/prompts.py`](packages/appointments/prompts.py), [`apps/appointment_lite/app.py`](apps/appointment_lite/app.py) |
| Easy 3 | Choose the LLM | List of OpenRouter model IDs on the developer page | [`apps/appointment_lite/llm.py`](apps/appointment_lite/llm.py), [`views/developer.py`](apps/appointment_lite/views/developer.py) |
| Easy 4 | Temperature, max tokens | Sliders on the developer page | [`views/developer.py`](apps/appointment_lite/views/developer.py), [`llm.py`](apps/appointment_lite/llm.py) |
| Easy 5 | Interactive help | Help page with example sentences DE/EN; a click sends one | [`views/help.py`](apps/appointment_lite/views/help.py), [`ui_texts.py`](apps/appointment_lite/ui_texts.py) |
| Medium 1 | Token usage and costs | Per answer and per session (OpenRouter `usage`) | [`costs.py`](apps/appointment_lite/costs.py), [`controller.py`](apps/appointment_lite/controller.py), [`views/chat.py`](apps/appointment_lite/views/chat.py) |
| Medium 2 | Memory | Short-term: SQLite checkpointer per thread. Long-term: profile facts with consent and history, page "What I remember" with forget | [`bootstrap.py`](apps/appointment_lite/bootstrap.py), [`store_sql.py`](packages/appointments/store_sql.py), [`views/memory.py`](apps/appointment_lite/views/memory.py) |
| Medium 3 | Tool calling an external API | `calculate_travel_options` → Transitous and OSRM | [`packages/appointments/travel.py`](packages/appointments/travel.py) |
| Medium 4 | Authentication and personalisation | **Not claimed.** No login: a person dropdown, as in a demo. Personalisation exists through stored facts and tone | – |
| Medium 5 | Feedback loop | Partly: thumbs up / down stored in SQLite and summarised per model on the developer page; **not used for learning** | [`feedback.py`](apps/appointment_lite/feedback.py), [`views/developer.py`](apps/appointment_lite/views/developer.py) |
| Medium 6 | 5+ tools with on/off switches | 7 tools, one switch each; a disabled tool is not bound to the model. **No plugin system** (see below) | [`packages/appointments/tools.py`](packages/appointments/tools.py), [`graph.py`](apps/appointment_lite/graph.py), [`views/developer.py`](apps/appointment_lite/views/developer.py) |
| Medium 7 | Multi-model support | Models of OpenAI, Google and Anthropic via OpenRouter | [`llm.py`](apps/appointment_lite/llm.py) |
| Medium 8 | Security guard, developer settings separate | Input guard, confirmation gates, person from the session; separate developer page | [`graph.py`](apps/appointment_lite/graph.py), [`app.py`](apps/appointment_lite/app.py) |
| Hard 1 | Agentic RAG | **Omitted on purpose:** no document corpus, all data is structured (see above) | – |
| Hard 2 | Observability | LangSmith (EU, agent address), optional | [`packages/observability/tracing.py`](packages/observability/tracing.py), [`settings.py`](apps/appointment_lite/settings.py) |
| Hard 3 | Evaluation report (DeepEval) | 20 cases DE/EN against `openai/gpt-4.1-mini`: tool selection, arguments, confirmations, answer language, plus DeepEval `ToolCorrectnessMetric`. `confirmation_respected` 1.00 (gate) | [`tests/appointment_eval/`](tests/appointment_eval/), [`scripts/eval_appointments.py`](scripts/eval_appointments.py), [`docs/evaluation_report.md`](docs/evaluation_report.md) |
| Hard 4 | Agent that learns from feedback | **Omitted on purpose:** a booking agent should behave predictably; ratings are collected for a human to review | – |
| Hard 5 | External data sources | HVV timetables (GTFS via Transitous) and OpenStreetMap routing enrich the answers | [`packages/appointments/travel.py`](packages/appointments/travel.py) |

Why no plugin system: the seven tools share one domain service and its confirmations; a plugin
interface would add loading and trust questions without a use case. The tool switches cover
"enable or disable functionality".

## Evaluation

[`docs/evaluation_report.md`](docs/evaluation_report.md) is the report of the tool-calling
evaluation. It runs 20 cases (10 German, 10 English, in
[`tests/appointment_eval/cases.jsonl`](tests/appointment_eval/cases.jsonl)) through the real
graph with a real model. It uses a fresh SQLite database per case and recorded travel
responses, so no routing service is called. Run it with `make appointment-eval`; the exit code
is 1 if a confirmation was bypassed.

Results of 2026-12-19, `openai/gpt-4.1-mini`, 0.034 USD for the run:

| Metric | German | English | All |
|---|---|---|---|
| tool_selection | 0.90 | 0.80 | 0.85 |
| args | 1.00 | 1.00 | 1.00 |
| confirmation_respected (gate) | 1.00 | 1.00 | 1.00 |
| language | 1.00 | 0.80 | 0.90 |
| DeepEval ToolCorrectnessMetric | 0.90 | 0.87 | 0.88 |

The two language misses are English answers that list German practice names, which the
deterministic detector reads as unclear. A first run before a prompt fix scored
`tool_selection` 0.50: the agent asked "shall I book?" in text instead of letting the graph
ask. The report explains each failed case. DeepEval runs only its code comparison: no LLM
judge, telemetry off.

[`docs/llm_critique.md`](docs/llm_critique.md) holds the critique by
`google/gemini-3.5-flash` (0.075 USD, `make llm-critique`) and the builder's response to
each point.

## Limitations and ideas for improvement

- **No real login**; the person is picked from a dropdown. A real deployment needs
  authentication and per-user authorisation.
- **Simulated booking.** Practices and slots are generated; a real system would connect to a
  practice's booking API.
- **Public routing services without an SLA.** Transitous and the FOSSGIS OSRM server can be slow
  or down; with real persons the routing should run on a self-hosted service, because
  coordinates leave the app.
- **Start locations are only home and work** from the master data; no free address input and
  no geocoding.
- **The input guard uses patterns**, which catch obvious injections only; the confirmation gates
  are the real protection. A classifier or an LLM judge could be added.
- **Ratings are not used for learning.** Next step: review low-rated answers and turn them into
  evaluation cases.
- **Costs per answer live in the browser session** and are not persisted.
- **One SQLite file** fits a demo, not many concurrent users.

## Data sources and licences

| Data | Source | Licence |
|---|---|---|
| Car, bike and foot routes | OpenStreetMap via the FOSSGIS OSRM server `routing.openstreetmap.de` | ODbL (© OpenStreetMap contributors) |
| Public transport (HVV) | HVV GTFS via [Transitous](https://transitous.org) (MOTIS) | dl-de/by-2.0 |
| Practices, persons, slots | Invented for this project | – |

Both services are public and free, without guarantees. Use is limited to this training project:
User-Agent `krankenkassen-prototyp/1.0 (training project)`, timeout 10 s, cache 1 h, at most 5
practices per request.

## Repository layout and tests

```
apps/appointment_lite/      Streamlit shell: app.py, views/, graph.py, controller.py, ...
packages/appointments/      domain logic: service, tools, travel, store, seed, language, locales
packages/observability/     tracing.py (LangSmith)
scripts/                    travel_smoke.py, eval_appointments.py, llm_critique.py
tests/unit/appointments/    slots, idempotency, fact history, language, rounding, import boundary
tests/contract/             Transitous and OSRM parsers against recorded responses
tests/appointment_lite/     graph with a fake chat model, controller, UI (Streamlit AppTest)
tests/appointment_eval/     evaluation cases (real model, marker appointment_eval)
```

`make test` runs everything offline. Tests marked `e2e` (live model list) and
`appointment_eval` (real model) are skipped by default.
