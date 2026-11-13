# Testing

All tests use pytest. Markers select the category (Spec 8):

| Marker | What it covers | Needs | Command |
|---|---|---|---|
| `unit` | Pure logic: domain rules, deadline calculator, chunking, fusion, validation, UI helpers | nothing | `uv run pytest` |
| `graph` | LangGraph flows with scripted fake models (`tests/fakes.py`), in-memory checkpointer and events, SQLite seeded with the real dataset | nothing | `uv run pytest` |
| `contract` | FastAPI endpoints and the NDJSON stream with the test graph wired in | nothing | `uv run pytest` |
| `integration` | Postgres, Kafka, Chroma, checkpointer and ingest against the running stack | `make up` | `make test-int` |
| `e2e` | Full stories through the API with real OpenRouter models | `make up` + key | `make e2e` |
| `eval` | Model and RAGAs evaluation scripts (`scripts/`) | `make up` + key | see README |

`uv run pytest` runs `unit`, `graph` and `contract` (the default `addopts`).

Note: `tests/integration/test_reset_demo.py` resets the local database and the Kafka topics
(the fictional seed is reloaded). Running the integration tests clears local demo
conversations.

## Graph-test coverage matrix (Spec 8.2)

`tests/graph/test_coverage_matrix.py` maps every subgraph (`benefit_history`,
`care_guidance`, `notice_objection`, `rag`) × every required case (`route`,
`clarification`, `interrupt_before_effect`, `resume_after_confirm`, `abort_after_reject`,
`invalid_tool_call`, `timeout`, `crisis`) to the test that covers it, or to `n/a: <reason>`.
A meta-test collects the graph tests in a subprocess and fails if a referenced test does not
exist or a cell is empty.

## Fakes

- `FakeChatModel` returns scripted outputs (an `AIMessage`, a Pydantic instance for
  structured output, or an exception to raise) and records every message list it received.
  The safety classifier answers "all clear" unless a `SafetyVerdict` is scripted.
- `FakeKnowledgeStore` returns preset hits per collection and query substring.
- `tests/support/graph_env.py` builds the whole graph with these fakes; contract tests use
  the same builder through `create_app(state_builder=…)`.
