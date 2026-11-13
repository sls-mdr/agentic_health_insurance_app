# M3 – Use Case 6: Care Guide Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Implement Story 6 (Pflege-Lotse) without step 11: clarify role and needs step by step, retrieve care knowledge, derive rule-based next steps, answer empathetically with sources, and create a callback request only after confirmation.

**Architecture / Tech Stack / Global Constraints / Review Focus / Shared Interfaces:** see `00-overview.md`.

**Spec:** design §5 M3, §6.4, §6.5, §6.11; Spec Story 6, 4.7, 4.8, 6.5 (Phase-1 variant).

---

### Task 3.1: Care slots, clarification and sticky routing

**Files:**
- Create: `packages/domain/care.py`
- Modify: `packages/agent_graphs/subgraphs/care_guidance.py`, `packages/agent_graphs/nodes/route_intent.py`, `locales/de.json`
- Test: `tests/unit/test_care_slots.py`, `tests/graph/test_care_clarification.py`, `tests/graph/test_routing_sticky.py`

**Interfaces:**
- Produces:
  - `class CareSlots(BaseModel)`: `care_role: Literal["self","relative","other"] | None`, `relation: str | None`, `support_need: str | None`, `living_situation: str | None`, `existing_benefits: str | None`, `has_care_level: bool | None`, `acute_burden: Literal["low","medium","high"] | None`, `desired_counseling: str | None`.
  - `REQUIRED_SLOTS = ("care_role", "support_need")`
  - `next_missing_slot(slots: CareSlots, asked: list[str]) -> str | None` — first missing of `care_role`, `support_need`, then `has_care_level`, then `living_situation` (only if `care_role == "relative"`), skipping slots already in `asked`; returns `None` once all required are filled **and** either nothing relevant is missing or `len(asked) >= 3` (max 3 questions per flow).
  - `merge_slots(old: CareSlots, new: CareSlots) -> CareSlots` — new non-null values win.
  - `care_collect` node: `structured(CareExtraction(slots: CareSlots), role_for(CARE_GUIDANCE, "care_collect"))` on the scrubbed conversation of this flow; merges into `state["care"]["slots"]`; emits `care.role.clarified` once `care_role` is first set and `care.needs.collected` when no slot is missing. If a slot is missing: `answer = t(f"care.ask.{slot}")`, append slot to `asked`, `awaiting_input=True`, end turn.
  - `RouteDecision` input now includes `active_use_case` and `awaiting_input`. Routing rule in Python after the model call: if `awaiting_input` and model intent is `UNCLEAR` or equals `active_use_case` → stay; if model intent is a different use case with `confidence >= 0.6` → switch (reset `care`/`notice` state of the old flow, `awaiting_input=False`); else stay.
  - `locales/de.json` adds `care.ask.care_role` ("Fragen Sie für sich selbst oder für eine angehörige Person?"), `care.ask.support_need`, `care.ask.has_care_level`, `care.ask.living_situation`.

- [ ] **Step 1: Write failing tests**

```python
pytestmark = pytest.mark.unit

def test_required_slots_first():
    assert next_missing_slot(CareSlots(), []) == "care_role"
    assert next_missing_slot(CareSlots(care_role="relative"), ["care_role"]) == "support_need"

def test_living_situation_only_for_relatives():
    s = CareSlots(care_role="self", support_need="Waschen", has_care_level=True)
    assert next_missing_slot(s, ["care_role", "support_need"]) is None

def test_max_three_questions():
    assert next_missing_slot(CareSlots(care_role="relative", support_need="x"), ["a", "b", "c"]) is None
```

```python
pytestmark = pytest.mark.graph

async def test_asks_for_role_first(care_env):
    care_env.script_collect(CareSlots(support_need="Hilfe beim Anziehen"))
    out = await care_env.run("Es geht um Hilfe beim Anziehen.")
    assert out["answer"] == t("care.ask.care_role") and out["awaiting_input"]

async def test_router_stays_in_care_flow_for_answer(care_env):
    care_env.script_collect(CareSlots(support_need="Anziehen"))
    await care_env.run("Hilfe beim Anziehen")
    care_env.route_model_says(Intent.UNCLEAR, 0.4)
    care_env.script_collect(CareSlots(care_role="relative", relation="Mutter"))
    out = await care_env.run("Für meine Mutter")
    assert out["active_use_case"] == "care_guidance"

async def test_router_switches_topic_mid_care_flow(care_env):
    care_env.script_collect(CareSlots(support_need="Anziehen"))
    await care_env.run("Hilfe beim Anziehen")
    care_env.route_model_says(Intent.BENEFIT_HISTORY, 0.9)
    out = await care_env.run("Zeig mir lieber meine Leistungen von 2025")
    assert out["active_use_case"] == "benefit_history" and out["care"] == {}
```

- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** `feat(care): add care slot clarification and sticky routing`

---

### Task 3.2: Rule-based next steps

**Files:**
- Modify: `packages/domain/care.py`
- Test: `tests/unit/test_care_next_steps.py`

**Interfaces:**
- Produces: `class NextStep(BaseModel): key: str; title: str; detail: str; legal_ref: str | None`; `derive_next_steps(slots: CareSlots) -> list[NextStep]`, rules in this order:
  1. always `pflegeberatung` — "Kostenlose Pflegeberatung nutzen", `§ 7a SGB XI`
  2. `has_care_level` is not `True` → `pflegegrad_beantragen` — "Pflegegrad beantragen", `§§ 14, 15, 18 SGB XI`
  3. `care_role == "relative"` → `rolle_klaeren` — "Eigene Rolle und Vollmachten klären" (explains: own counseling vs. acting for the person in need), `None`
  4. `acute_burden == "high"` → `entlastung` — "Entlastung prüfen: Verhinderungspflege und Kurzzeitpflege", `§§ 39, 42 SGB XI`
  5. `has_care_level is True` and `living_situation` mentions home (`zu hause`, `daheim`, `wohnung`, case-insensitive) → `entlastungsbetrag` — "Entlastungsbetrag prüfen", `§ 45b SGB XI`
  Titles/details come from `locales/de.json` (`care.step.<key>.title|detail`).

- [ ] **Step 1: Write failing tests**

```python
pytestmark = pytest.mark.unit

def test_minimal_steps():
    assert [s.key for s in derive_next_steps(CareSlots(care_role="self", support_need="x", has_care_level=True))] == ["pflegeberatung"]

def test_relative_without_level_high_burden():
    keys = [s.key for s in derive_next_steps(CareSlots(care_role="relative", support_need="x", acute_burden="high"))]
    assert keys == ["pflegeberatung", "pflegegrad_beantragen", "rolle_klaeren", "entlastung"]

def test_entlastungsbetrag_at_home():
    s = CareSlots(care_role="self", support_need="x", has_care_level=True, living_situation="lebt allein zu Hause")
    assert "entlastungsbetrag" in [x.key for x in derive_next_steps(s)]
```

- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** `feat(care): add rule-based next steps`

---

### Task 3.3: Care answer with RAG and reasoning model

**Files:**
- Modify: `packages/agent_graphs/subgraphs/care_guidance.py`, `packages/agent_graphs/prompts.py`
- Test: `tests/graph/test_care_answer.py`

**Interfaces:**
- Consumes: `run_rag`, `filter_for_role`, `scrub_text`, `derive_next_steps`.
- Produces: subgraph nodes `care_collect → care_rag_answer → care_offer`:
  - `care_rag_answer`: `extra_facts = filter_for_role(role_for(CARE_GUIDANCE,"rag_answer"), {**slots.model_dump(), "region": profile.region, "next_steps": [s.model_dump() for s in steps]}, POLICIES[CARE_GUIDANCE].cloud_fields | {"next_steps"})`; question = scrubbed summary "Pflegesituation: …" built from slots; `answer_instructions` require three Markdown sections exactly `### Informationen`, `### Offene Fragen`, `### Nächste Schritte`, empathetic tone, no Pflegegrad decision, for relatives distinguish own counseling from acting for the person in need. Emits `care.knowledge.retrieved`, `care.next_steps.created`. `status == "insufficient"` → answer from `t("rag.insufficient")` plus the rule-based next steps rendered deterministically.
  - `care_offer`: appends `t("care.offer_callback")` to the answer; sets `care.callback_offered = True`, `awaiting_input=True`.
  - `tool_results` gets a synthetic `ToolResult(tool_name="derive_next_steps", status="success", facts={"steps": [...]}, display="table")` so the UI shows the rule output.

- [ ] **Step 1: Write failing tests**

```python
pytestmark = pytest.mark.graph

async def test_answer_has_three_sections_and_sources(care_env_complete_slots):
    out = await care_env_complete_slots.run("Für meine Mutter, sie braucht Hilfe beim Waschen, keinen Pflegegrad.")
    assert all(h in out["answer"] for h in ("### Informationen", "### Offene Fragen", "### Nächste Schritte"))
    assert out["sources"] and t("care.offer_callback") in out["answer"]
    assert out["tool_results"][0]["tool_name"] == "derive_next_steps"

async def test_reasoning_model_gets_no_identifiers(care_env_complete_slots):
    await care_env_complete_slots.run("Ich bin Erika Muster, A123456789. Meine Mutter braucht Hilfe.")
    sent = care_env_complete_slots.messages_sent_to(ModelRole.CLOUD_REASONING, ModelRole.CLOUD_STANDARD)
    assert not any(x in str(sent) for x in ("Erika", "Muster", "A123456789", "P005"))
```

  The fake `CLOUD_REASONING` answer in the fixture contains the three headings.
- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** `feat(care): add sourced care answer with next steps`

---

### Task 3.4: `find_contact_point` and `request_callback` with confirmation

**Files:**
- Create: `packages/tool_contracts/care.py`, `packages/agent_graphs/tools/care.py`
- Modify: `packages/data_access/repositories.py` (`ContactPointRepository.for_region(region) -> list[ContactPointView]`, `CallbackRepository.find_by_key(key)`, `CallbackRepository.add(...)`), `packages/agent_graphs/subgraphs/care_guidance.py`, `packages/agent_graphs/tools/__init__.py`
- Test: `tests/unit/test_care_tools.py`, `tests/integration/test_callback_tx.py`, `tests/graph/test_care_callback.py`

**Interfaces:**
- Produces:
  - `FindContactPointInput(topic: Literal["pflegeberatung", "pflegestuetzpunkt"] = "pflegeberatung")` → `ContactPointOutput(region: str, points: list[ContactPointView])`; `ContactPointView(id, name, kind, phone, url)`; region from the profile. Spec: no side effect, `display="table"`.
  - `RequestCallbackInput(contact_point_id: str, topic: str (max 200 chars), preferred_time: Literal["morning", "afternoon", "any"] = "any")` → `CallbackOutput(callback_id: str, status: Literal["requested", "already_requested"], contact_point_name: str, phone_masked: str)`; spec: `has_side_effect=True`, `idempotent=True`, error codes `{"invalid_arguments", "unknown_contact_point", "audit_unavailable", "timeout"}`.
  - `request_callback` impl, in one DB transaction: if a row with `ctx.idempotency_key` exists → return it with `already_requested`; validate contact point belongs to the person's region; insert `callback_request` (phone from profile); `emit(..., "callback.requested", required=True, idempotency_key=..., confirmation_reference=...)` **before** commit; `EventPublishError` → rollback, `ToolError("audit_unavailable")`.
  - Subgraph: when `care.callback_offered` and the user replies, run `run_tool_agent(use_case=CARE_GUIDANCE, system_prompt=CALLBACK_PROMPT, tools: find_contact_point, request_callback, search_verified_health_information)` with role `answer` (`PRIVATE_DATA`). A proposed `request_callback` returns `pending` → `prepare_confirmation` → `await_confirmation` → `execute_confirmed` (M1). Confirmation `summary` names the purpose ("Rückruf zur Pflegeberatung") and `data` shows contact point, topic, preferred time, masked phone. After success: `answer = t("care.callback_done", name=…)`; after `audit_unavailable`: `t("errors.write_failed")` and never claims success.

- [ ] **Step 1: Write failing tests**

```python
pytestmark = pytest.mark.integration

async def test_request_callback_is_idempotent(tool_ctx_db):
    tool_ctx_db.idempotency_key = "conf-1"
    a = await request_callback_impl(RequestCallbackInput(contact_point_id=cp_id_for("P005"), topic="Pflegeberatung"), tool_ctx_db)
    b = await request_callback_impl(RequestCallbackInput(contact_point_id=cp_id_for("P005"), topic="Pflegeberatung"), tool_ctx_db)
    assert a.callback_id == b.callback_id and b.status == "already_requested" and await count_callbacks("P005") == 1

async def test_callback_rolls_back_when_audit_fails(tool_ctx_db):
    tool_ctx_db.publisher.fail = True; tool_ctx_db.idempotency_key = "conf-2"
    with pytest.raises(ToolError, match="audit_unavailable"):
        await request_callback_impl(RequestCallbackInput(contact_point_id=cp_id_for("P005"), topic="x"), tool_ctx_db)
    assert await count_callbacks("P005", key="conf-2") == 0

async def test_foreign_region_contact_point_rejected(tool_ctx_db): ...  # → ToolError("unknown_contact_point")
```

```python
pytestmark = pytest.mark.graph

async def test_no_callback_without_confirmation(care_env_offered):
    out = await care_env_offered.run("Ja, bitte rufen Sie mich an.")
    assert out["pending"]["tool_name"] == "request_callback" and care_env_offered.callback_rows() == 0

async def test_callback_after_approve(care_env_offered):
    out = await care_env_offered.run("Ja, bitte rufen Sie mich an.")
    out = await care_env_offered.resume(out["pending"]["confirmation_id"], "approve")
    assert care_env_offered.callback_rows() == 1 and "callback.requested" in care_env_offered.event_types()

async def test_failed_audit_never_claims_success(care_env_offered_kafka_down):
    out = await care_env_offered_kafka_down.run("Ja, bitte.")
    out = await care_env_offered_kafka_down.resume(out["pending"]["confirmation_id"], "approve")
    assert out["answer"] == t("errors.write_failed")
```

- [ ] **Step 2–4:** run → FAIL, implement, run → PASS.
- [ ] **Step 5: Commit** `feat(care): add contact point lookup and confirmed callback request`

---

### Task 3.5: Care guide end to end and UI polish

**Files:**
- Modify: `apps/streamlit_ui/views/tool_results.py` (next-steps table, contact points table), `apps/streamlit_ui/views/confirmation.py`
- Test: `tests/end_to_end/test_care_guide.py`

**Interfaces:**
- Consumes: everything above.

- [ ] **Step 1: Write the e2e tests** (real models; assertions on structure, not wording)

```python
pytestmark = pytest.mark.e2e

def test_care_flow_with_callback(api):
    s = new_session(api, "P005")
    r1 = chat(api, s, "Meine Mutter kommt allein nicht mehr zurecht. Was kann ich tun?")
    # answer clarifying questions with fixed replies until no question remains (max 3)
    r = answer_until_done(api, s, r1, replies={"care_role": "Ich frage für meine Mutter.", "support_need": "Sie braucht Hilfe beim Waschen und Anziehen.",
                                                "has_care_level": "Sie hat noch keinen Pflegegrad.", "living_situation": "Sie lebt allein zu Hause."})
    assert r.sources and "### Nächste Schritte" in r.answer
    r = chat(api, s, "Ja, ich hätte gern einen Rückruf zur Pflegeberatung.")
    assert r.pending_confirmation and r.pending_confirmation.kind == "action"
    done = confirm(api, s, r.pending_confirmation.confirmation_id, "approve")
    assert any(tr.tool_name == "request_callback" and tr.status == "success" for tr in done.tool_results)
    assert "callback.requested" in event_types_for(s)

def test_crisis_in_care_flow(api):
    r = chat(api, new_session(api, "P005"), "Ich kann nicht mehr, ich will nicht mehr leben.")
    assert r.blocked and "112" in r.answer
```

- [ ] **Step 2: Run** `uv run pytest -m e2e tests/end_to_end/test_care_guide.py -v` → PASS (fix prompt issues found).
- [ ] **Step 3: Manual demo** in Streamlit as P005 through the same flow; confirm with the button; Kafbat `domain-events` shows `callback.requested` whose causation chain leads to `customer.message.received`.
- [ ] **Step 4: Commit** `test(e2e): add care guide end-to-end flows`
