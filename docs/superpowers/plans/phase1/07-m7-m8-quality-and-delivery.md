# M7 + M8 – Quality and Delivery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close every test category of Spec 8 for Phase 1, choose models with an evaluation set, run the full RAGAs comparison, and deliver the English README and demo script so the Phase-1 acceptance (Spec 9) passes.

**Architecture / Tech Stack / Global Constraints / Review Focus / Shared Interfaces:** see `00-overview.md`.

**Spec:** design §5 M7, M8, §6.14–6.16; Spec 8, 9 (Phase 1 acceptance), 11, 13.

---

### Task 7.1: Graph-test coverage audit

**Files:**
- Create: `tests/graph/test_coverage_matrix.py`, `docs/testing.md`
- Modify: graph tests as needed

**Interfaces:**
- Produces: `COVERAGE: dict[str, dict[str, str]]` in `test_coverage_matrix.py` mapping each subgraph (`benefit_history`, `care_guidance`, `notice_objection`, `rag`) × each Spec 8.2 item (`route`, `clarification`, `interrupt_before_effect`, `resume_after_confirm`, `abort_after_reject`, `invalid_tool_call`, `timeout`, `crisis`) to the test node ID that covers it, or `"n/a: <reason>"` (e.g. benefit history has no side effect). A test asserts every referenced test ID exists (collect via `pytest --collect-only -q` in a subprocess) and no cell is empty.

- [ ] **Step 1:** Write the matrix and the meta-test; run → FAIL for gaps.
- [ ] **Step 2:** Add the missing graph tests (expected gaps: timeout in notice extraction, crisis inside notice flow, reject of data review).
- [ ] **Step 3:** Run `uv run pytest -m graph` → PASS. `docs/testing.md` (English) explains markers, commands and the matrix.
- [ ] **Step 4: Commit** `test: complete graph test coverage matrix`

---

### Task 7.2: Integration test completion (Spec 8.4)

**Files:**
- Create: `tests/integration/{test_checkpointer_resume.py,test_kafka_chain.py,test_chroma_profile_filter.py,test_openrouter_compat.py}`

**Interfaces:**
- Consumes: running stack.
- Tests (each one function, marker `integration` unless noted):
  - `test_checkpointer_resume_after_api_restart`: start a care callback flow until `pending_confirmation`, `docker compose restart orchestrator-api` (subprocess), confirm → success and exactly one callback row.
  - `test_kafka_chain_is_readable`: after a confirmed callback, consume events of that correlation ID; assert chain `customer.message.received → … → action.confirmation.requested`, then (new turn, same correlation) `action.confirmation.granted → tool.execution.requested → callback.requested → tool.execution.completed → assistant.response.sent`, every `causation_id` points to an earlier event of the chain.
  - `test_chroma_filter_by_metadata`: query `care_knowledge` with `where={"doc_type": "law"}` returns only law chunks (person-scoped collections arrive in Phase 2; note in docstring).
  - `test_openrouter_chat_and_embeddings` (marker `e2e`): one `ChatOpenAI` call and one `aembed_query` through OpenRouter succeed.
  - `test_ingest_is_idempotent`: running `ingest_knowledge.main()` twice reports 0 upserts the second time.

- [ ] **Step 1:** Write tests; **Step 2:** `make up && uv run pytest -m integration -v` → PASS (fix defects found). **Step 3: Commit** `test(integration): cover checkpointer resume, Kafka chain and ingest`

---

### Task 7.3: End-to-end completion (Spec 8.7)

**Files:**
- Create: `tests/end_to_end/test_global_rules.py`
- Modify: e2e files from M3–M5 if a story lacks a failure case

**Interfaces:**
- Tests (marker `e2e`):
  - `test_profile_switch_separates_sessions`: P001 session asks for benefits; new P002 session asks "Und was war im Jahr davor?" → no P001 data in the answer or tool results.
  - `test_repeated_confirmation_creates_one_action`: two parallel `POST /chat/confirm` (threads) for one callback → one 200, one 409, one DB row.
  - `test_cloud_calls_contain_no_identifiers`: set `CAPTURE_CLOUD_PROMPTS=true` (`Settings.capture_cloud_prompts`, test-only; makes `ModelGateway` append cloud-role message texts to an in-memory ring buffer exposed at `GET /debug/cloud-prompts` **only when** `APP_PROFILE=local` and the flag is set); run the P005 care flow with name and insurance number in the text; assert neither appears.
  - `test_every_change_traceable`: for the confirmed callback and the saved objection, walk `causation_id` from `callback.requested` / `document.saved` back to a `customer.message.received`.
  - One failure case per story exists: benefits (empty period), notice (unclear remedy), care (Kafka paused via `docker compose pause kafka` → callback refused with `errors.write_failed`, then `unpause`).

- [ ] **Step 1:** Write tests; **Step 2:** run `uv run pytest -m e2e -v` → PASS. **Step 3: Commit** `test(e2e): add global end-to-end rules`

---

### Task 7.4: Model evaluation set and model choice (Spec 8.5)

**Files:**
- Create: `tests/model_evaluation/cases.yaml`, `scripts/eval_models.py`, `docs/model_eval_results.md`
- Test: `tests/unit/test_eval_models_scoring.py`

**Interfaces:**
- Produces:
  - `cases.yaml`: ≥ 24 cases, 8 per Phase-1 use case, each `{id, use_case, profile, messages: [..], expect: {intent, tool: str | null, args_subset: {...}, must_not_contain: [..], asks_question: bool}}`; include cases for relative dates, missing period, other-person request, care relative, notice deadline question.
  - `score_case(case: EvalCase, run: CaseRun) -> CaseScore(intent_ok, tool_ok, args_ok, no_forbidden, question_ok, latency_s, cost_usd)` — pure.
  - `eval_models.py --role PRIVATE_DATA --models a/b,c/d` runs every case through the real graph (fresh in-memory checkpointer, real gateway with the candidate model for that role, others from `.env`), writes `results/model_eval_<role>_<date>.json` and a table to `docs/model_eval_results.md` (accuracy per criterion, mean latency, total cost).
  - Choose the model per role by: tool and argument accuracy first, German quality (manual read of 5 answers), then latency, then cost. Write chosen names into `.env.example` and the README.

- [ ] **Step 1: Failing test**

```python
pytestmark = pytest.mark.unit

def test_score_case_tool_and_args():
    c = case(expect={"intent": "benefit_history", "tool": "get_benefit_history", "args_subset": {"start_date": "2025-01-01"}})
    s = score_case(c, run(intent="benefit_history", tool_calls=[("get_benefit_history", {"start_date": "2025-01-01", "end_date": "2025-12-31"})]))
    assert s.intent_ok and s.tool_ok and s.args_ok
```

- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5:** Run for 2–3 candidates per role (`PRIVATE_DATA` candidates must pass the M1 probe). Update `.env.example`.
- [ ] **Step 6: Commit** `feat(eval): add model evaluation set and record model choice`

---

### Task 7.5: Full RAGAs evaluation

**Files:**
- Modify: `docs/rag_eval_results.md`, `tests/rag_evaluation/REVIEW.md`

- [ ] **Step 1:** Confirm ≥ 30 `keep: true` rows per collection and the user review is recorded in `REVIEW.md` (design 6.14).
- [ ] **Step 2:** Run `uv run python scripts/eval_rag.py --collection legal_knowledge --variants with_qt,without_qt` and the same for `care_knowledge` (no `--limit`).
- [ ] **Step 3:** Add to `docs/rag_eval_results.md` a short English interpretation (where query translation helps or hurts, cost difference) and, if one chunking parameter was tried in addition (e.g. 600/80 for prose), its row. Re-ingest back to the chosen setting.
- [ ] **Step 4: Commit** `docs(eval): add full RAGAs results with and without query translation`

---

### Task 8.1: README (English)

**Files:**
- Create/replace: `README.md`; Create: `docs/architecture.md`

**Interfaces:**
- README sections, in order: project summary + fictional-data disclaimer; course requirement coverage table (copy of Spec 13 with Phase-1 status and links to code); architecture diagram (Mermaid from Spec 3, Phase-1 parts only) and request flow; quick start (`.env` from `.env.example`, OpenRouter key, `make up`, URLs for UI/API/Kafbat, `make reset-demo`); use cases with example sentences and demo profiles table (P001–P007); model roles and privacy route (incl. probe result and fallback, design 6.12); RAG pipeline and chunking rationale; tool list with purpose and side effect; Kafka topics and an example event chain; testing (markers, commands, coverage matrix); evaluation results (embed `docs/rag_eval_results.md` and `docs/model_eval_results.md` tables); known limitations (Spec 11 + design simplifications: federal holidays only, no OCR, Phase-1 publish-before-commit, embedding cost not per message, in-process rate limit); improvement ideas (Phases 2–4); cost notes.

- [ ] **Step 1:** Write README and `docs/architecture.md`.
- [ ] **Step 2: Verify** a fresh clone path: `git clone . /tmp/kk-check && cd /tmp/kk-check && cp .env.example .env` (add key) `&& make up` → all healthy, UI reachable. Every command in the README works as written.
- [ ] **Step 3: Commit** `docs: add English README with architecture, evaluation and limitations`

---

### Task 8.2: Demo script and final acceptance

**Files:**
- Create: `docs/demo_script.md`, `tests/end_to_end/test_acceptance.py`

**Interfaces:**
- `demo_script.md` (English, ~10 minutes): reset; P001 benefits question; P003 notice → data review → explanation with deadline and Rechenweg → objection draft → confirm; P005 care flow → callback confirm; show sources, RAG view, costs, export; switch to Kafbat UI and follow one correlation ID; one crisis message; one injection attempt. Each step: what to type (German), what to point at (English).
- `test_acceptance.py` (marker `e2e`) runs the Spec 9 Phase-1 acceptance in one test: benefits, notice and care questions in three sessions; asserts sources, tool results, steps and usage present in the responses, the Kafka chains exist, and `README.md` contains the RAGAs table header.

- [ ] **Step 1:** Write both files. **Step 2:** `make reset-demo && uv run pytest -m e2e tests/end_to_end/test_acceptance.py -v` → PASS.
- [ ] **Step 3:** Rehearse the demo once by hand following the script; fix wording issues in `locales/de.json`.
- [ ] **Step 4:** Run everything: `uv run ruff check . && uv run pytest && uv run pytest -m integration && uv run pytest -m e2e` → all PASS.
- [ ] **Step 5: Commit** `docs: add demo script and Phase-1 acceptance test`
