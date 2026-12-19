# Review preparation

Talking points along the evaluation criteria of `135.md`, then the questions a reviewer is
most likely to ask, with short answers. Details and file links are in the
[exam README](../../exam/README.md).

## Problem definition

- **Problem in one sentence:** finding a doctor's appointment means comparing specialty,
  known practices, real door-to-door travel time with the transport I actually have, and free
  slots; booking portals show slots but not the trip, and they forget that I sold my car.
- **How the app solves it:** one conversation in German or English; the agent searches
  practices, computes real travel times (bus and train, car, bike, foot), shows slots and
  books, and remembers facts like "no car" after asking.
- **Target users:** insured persons of a health insurer in Hamburg; the demo persons are
  fictional.

## Understanding core concepts

**How an agent works.** A model in a loop: it reads the conversation, decides to answer or to
call a tool, gets the tool result back, and decides again. State (messages, language, consent)
lives in the LangGraph state and is checkpointed per thread.

**Agent types, and why this one.**

| Type | Fits when | Here |
|---|---|---|
| Fixed chain (prompt → answer) | one step, no decisions | cannot ask follow-up questions or react to `slot_taken` |
| Router | pick one of several fixed paths | used in the full app to choose the use case; too rigid inside the booking dialogue |
| Tool-calling / ReAct agent | next step depends on the last result | **chosen**: one agent, 7 tools, deterministic gates |
| Plan-and-execute | long tasks with a stable plan | the plan changes after every result |
| Multi-agent | separate skills that must cooperate | coordination overhead without benefit for 7 tools |

**Function calling, step by step** (`apps/appointment_lite/graph.py`):

1. The Pydantic argument models in `packages/appointments/tools.py` become JSON schemas;
   `chat.bind_tools(...)` sends only the enabled tools to the model.
2. The model answers with `tool_calls` (name + JSON arguments) in the OpenAI format, via
   OpenRouter.
3. `prepare` validates each call: unknown or disabled tool, invalid arguments → an error code
   back to the model. It builds the confirmation texts from fixed templates.
4. `confirm` pauses with `interrupt()` for booking, cancellation, saving a fact and the
   external transfer. The UI resumes with `Command(resume={"approve": ...})`.
5. `tools` runs only approved calls, with the arguments that were shown, and returns JSON as a
   `ToolMessage`. The model then writes the answer.

**Code organisation.** Domain logic in `packages/appointments` (framework-free, imports only
stdlib, Pydantic, SQLAlchemy, httpx; a test enforces it). The app shell in
`apps/appointment_lite`: graph, controller (one asyncio loop), views (one file per page),
settings, costs, feedback. Storage and travel behind protocols (`ports.py`), so the same
package runs on Postgres in the full app and on SQLite here.

**Error scenarios and edge cases** (each has a test):

| Scenario | Behaviour |
|---|---|
| Slot taken between search and booking | `slot_taken`, agent offers the next slots |
| Double click on "Book" | idempotent: one booking (call ID is the idempotency key) |
| Double click on "Yes" while the next confirmation appears | the click belongs to the shown confirmation only; the second one stays open |
| Fact changed between confirmation and execution | `stale_value`, nothing overwritten |
| One travel mode fails | shown as "not computable", never a guessed number |
| All travel services down | `travel_unavailable`, agent offers to search without travel times |
| Person without work address asks "from work" | `location_unknown`, agent asks |
| Cancel someone else's booking | `not_owner` (no tool takes a person ID) |
| Prompt injection, empty or 2000+ characters | refused before the model is called |
| Model loops on tools | after 6 rounds it must answer without tools |
| Mixed languages | current input wins; "ok" keeps the last clear language |

## Technical implementation

- **Front end:** Streamlit with `st.dialog` for confirmations, pages chosen in the sidebar, tool results as tables/cards, thumbs per answer. Tested with Streamlit `AppTest`.
- **Knowledge base:** structured data instead of documents: 20 fictional practices on real
  Hamburg streets, 3 demo persons, generated slots; live travel data from Transitous (HVV
  GTFS) and OSRM (OpenStreetMap).
- **Security:** input guard; confirmation gates in code, not in the prompt; person from the
  session, never from the model; coordinates rounded to ~100 m and sent only after consent;
  developer page separate; PII anonymizer for traces; no secrets in the repo (`.env` ignored,
  export copies only tracked files and a test scans it).

## Reflection and improvement

**Known problems:** no real login; simulated booking; public routing services without SLA;
only home/work as start; regex input guard catches only obvious injections; ratings not used
for learning; one SQLite file is not for many users.

**Next steps I would take:** real authentication; connect a practice booking API; self-host
OSRM/MOTIS; geocode free addresses; turn low-rated answers into evaluation cases; add an LLM
or classifier guard; Postgres for multi-user.

**Prompting vs RAG vs agent:**

- Prompting alone: all knowledge is in the prompt or the model. Not here: data is live and
  bookings are side effects.
- RAG: answers from a large text corpus. Used in the full app (care and objection guidance),
  **not** here: the appointment data is structured and queried exactly by tools.
- Agent with tools: the next step depends on results and actions need confirmations. That is
  this use case.

## Likely questions

**Why LangGraph and not a plain LangChain agent?** I need `interrupt()` for human-in-the-loop
confirmations and a checkpointer so a paused conversation survives a page reload. A graph also
makes the gates explicit nodes instead of prompt rules.

**What stops the model from booking without asking?** The graph, not the prompt. `book_appointment`
has a confirmation kind; `prepare` turns it into an `interrupt()`; `tools` refuses anything not
approved (`not_confirmed`). The evaluation gate checks `confirmation_respected = 1.0`.

**How is long-term memory different from short-term?** Short-term: LangGraph checkpoints per
thread (person + session) in SQLite. Long-term: profile facts from a whitelist, saved only with
consent, with history and "forget". A fact beats master data (P101 sold her car).

**How do you detect the language?** Deterministically with word lists (stdlib), no model call.
Current input wins; unclear input keeps the last clear language, then the stored
`preferred_language`, then German. Confirmations use fixed templates in that language.

**What does the evaluation measure, and why DeepEval?** Tool selection (DeepEval
`ToolCorrectnessMetric`, deterministic, no LLM judge), argument match, confirmation respected,
answer language; 20 cases, half German, half English. Numbers and cost:
[`../evaluation_report.md`](../evaluation_report.md).

**What did the LLM critique find, and what did you change?** See the "Response" section of
[`../llm_critique.md`](../llm_critique.md).

**How much does it cost?** Shown per answer and per session in the app (OpenRouter returns the
cost). The default model `openai/gpt-4.1-mini` costs about 0.40 / 1.60 USD per million input /
output tokens.

**Which models can I choose?** `openai/gpt-4.1-mini` (default), `openai/gpt-5.4-mini`,
`google/gemini-3.5-flash`, `anthropic/claude-haiku-4.5`, all via OpenRouter.

**Why no plugin system?** The tools share one domain service and its confirmations; plugins
would add loading and trust questions without a use case. The tool switches cover enabling and
disabling functionality.

**What leaves the app?** To OpenRouter: the conversation. To Transitous/OSRM: rounded
coordinates only, after consent, no names or addresses. To LangSmith (optional): traces with
insurance numbers, IBANs, e-mails and phone numbers masked.

**What would break with real users?** Rate limits of the public routing services, one SQLite
file under concurrent writes, and the missing login. See "Known problems" above.
