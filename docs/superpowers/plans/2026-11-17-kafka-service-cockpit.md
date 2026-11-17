# Kafka mit Mehrwert – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Lesbare Kafka-Events, ein eigener Consumer-Dienst mit Service-Cockpit für Angestellte, ein getesteter Demo-Happy-Path sowie Vortrag und Demo-Skript.

**Architecture:** `event_contracts` ergänzt jedes Event um einen deutschen Klartext und sendet Header. `apps/service_worker` liest alle Topics als Consumer-Group `service-cockpit` und schreibt `service_event_log` und `service_inbox` in Postgres. `apps/service_cockpit` (Streamlit, Port 8502) zeigt diese Tabellen und schlägt nur Rückruf- und Krisen-Kontaktdaten nach.

**Tech Stack:** Python 3.13, aiokafka, SQLAlchemy async + Alembic, Streamlit 1.66.1, pytest (`unit`, `integration`, `e2e`), Docker Compose.

**Spec:** `docs/superpowers/specs/2026-11-17-kafka-service-cockpit-design.md`

## Global Constraints

- Keine Personendaten in Kafka: Name, Telefon, Versichertennummer, Nachrichtentexte, Rückruf-Thema dürfen weder im Payload noch in `summary` noch in Headern stehen.
- `EventEnvelope.summary: str | None = None`, `event_version` bleibt 1.
- Header: `event_type`, `use_case`, `actor_type`, `data_classification` (UTF-8, leere weglassen).
- Consumer-Group des Dienstes: `service-cockpit`; Tests: `service-cockpit-test-<uuid4 hex[:8]>`.
- Tabellen: `service_event_log(event_id PK, occurred_at, event_type, topic, summary, conversation_id, use_case, actor_type)`, `service_inbox(event_id PK, kind, occurred_at, title, conversation_id, insured_person_id, ref_id, status, done_at)`; `kind ∈ {callback, security, objection}`, `status ∈ {open, done}`.
- Arbeitsliste: `callback.requested` → callback (`ref_id=payload.callback_id`); `security.crisis.detected`, `security.injection.detected`, `security.foreign_profile.denied` → security; `document.saved` mit `payload.kind == "objection_draft"` → objection (`ref_id=payload.document_id`).
- Cockpit schlägt nur nach: Rückruf-Details über `ref_id`; Name/Telefon bei `security.crisis.detected` über `insured_person_id`. Andere Sicherheits-Hinweise anonym.
- Cockpit: Port 8502, Aktualisierung alle 3 s, Lagebild = letzte 30 Protokolleinträge, Technik-Box im Stil `tech-…` aus `apps/streamlit_ui/theme.py`.
- Chat-App darf nicht von Worker oder Cockpit abhängen.
- Sprache aller sichtbaren Texte: Deutsch.
- Tests: `.venv/bin/python -m pytest -q tests/unit` (immer), `-m integration` (Stack läuft), `-m e2e` (Stack + Key).

## Review Focus

1. Gleiches Event zweimal zugestellt (Neustart vor Commit) → genau ein Protokoll- und höchstens ein Arbeitslisten-Eintrag. Test in Task 3.
2. Nachricht ist kein gültiges `EventEnvelope` (z. B. alter Test-Müll im Topic) → Worker loggt, überspringt, committet, läuft weiter. Test in Task 3.
3. `callback.requested` kommt vor dem Commit an → Karte „Details werden geladen …“, später gefüllt. Test in Task 4.
4. Neues Event-Typ ohne eigenen Text → Standardtext aus dem Typnamen, kein Fehler beim Senden. Test in Task 1.
5. Cockpit startet bei leerer Datenbank (direkt nach `reset-demo`) → leere Zustände mit Hinweistext, kein Fehler. Test in Task 4.

---

### Task 1: Lesbare Events (Klartext und Header)

**Files:**
- Create: `packages/event_contracts/summaries.py`
- Modify: `packages/event_contracts/envelope.py`, `context.py` (`new_event`), `publishers.py` (`KafkaEventPublisher.publish`), `__init__.py`
- Test: `tests/unit/test_event_summaries.py`, `tests/unit/test_kafka_headers.py`

**Interfaces:**
- Produces: `SAFE_FIELDS: frozenset[str]`, `describe(event_type: str, payload: dict) -> str`, `kafka_headers(event: EventEnvelope) -> list[tuple[str, bytes]]` (in `publishers.py`). `new_event` setzt `summary=describe(event_type, payload)`, wenn kein `summary` übergeben wurde.

- [ ] **Step 1: Failing tests schreiben**

```python
# tests/unit/test_event_summaries.py
from event_contracts import EVENT_TOPICS, EventContext
from event_contracts.summaries import SAFE_FIELDS, describe

UNSAFE = {"phone": "0151 999", "first_name": "Erika", "insurance_number": "M123456789",
          "topic": "Pflegeberatung für Mutter", "text": "Ich will nicht mehr", "message": "x"}

def test_every_event_type_has_own_text():
    texts = {t: describe(t, {}) for t in EVENT_TOPICS}
    assert all(texts.values())
    assert len(set(texts.values())) == len(texts)  # no shared fallback

def test_callback_text():
    s = describe("callback.requested", {"callback_id": "CB-1", "contact_point_id": "CP-03",
                                        "preferred_time": "nachmittags"})
    assert s.startswith("Rückruf angefragt") and "CP-03" in s and "nachmittags" in s

def test_no_personal_values_in_any_text():
    for t in EVENT_TOPICS:
        s = describe(t, dict(UNSAFE))
        assert not any(v in s for v in UNSAFE.values()), t
    assert not set(UNSAFE) & SAFE_FIELDS

def test_unknown_type_gets_default_text():
    assert describe("foo.bar.happened", {}) == "Ereignis: foo.bar.happened"

def test_new_event_sets_summary():
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id=None)
    e = ctx.new_event("security.crisis.detected", {"source": "rule"}, actor_type="system",
                      data_classification="internal")
    assert e.summary == describe("security.crisis.detected", {"source": "rule"})
```

```python
# tests/unit/test_kafka_headers.py
from event_contracts import EventContext
from event_contracts.publishers import kafka_headers

def test_headers_carry_type_use_case_actor_classification():
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id="P1",
                       use_case="care_guidance")
    e = ctx.new_event("callback.requested", {}, actor_type="tool", data_classification="personal")
    assert dict(kafka_headers(e)) == {"event_type": b"callback.requested",
        "use_case": b"care_guidance", "actor_type": b"tool", "data_classification": b"personal"}

def test_empty_use_case_header_is_left_out():
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id=None)
    e = ctx.new_event("customer.message.received", {}, actor_type="customer",
                      data_classification="personal")
    assert "use_case" not in dict(kafka_headers(e))
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_event_summaries.py tests/unit/test_kafka_headers.py`
Expected: FAIL (ImportError `event_contracts.summaries`).

- [ ] **Step 3: Umsetzen**

`summaries.py`: ein Dict Typ → Format-String pro Eintrag in `EVENT_TOPICS`; `SAFE_FIELDS` aus den tatsächlich gesendeten Payload-Feldern ableiten (alle `emit(…)`-Aufrufe in `packages/` und `apps/` durchsehen) und nur IDs, Zähler, Status, Quellen, Rollen, Tool-Namen aufnehmen. `describe` formatiert nur mit Feldern aus `SAFE_FIELDS` (fehlende Felder → „–“), Standardtext `f"Ereignis: {event_type}"`. `publish` sendet `headers=kafka_headers(event)`.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add packages/event_contracts tests/unit/test_event_summaries.py tests/unit/test_kafka_headers.py
git commit -m "feat(events): German summary and Kafka headers on every event"
```

### Task 2: Tabellen und Repository für das Cockpit

**Files:**
- Modify: `packages/data_access/models.py`, `packages/data_access/__init__.py`
- Create: `packages/data_access/service_repository.py`, `infra/migrations/versions/0002_service_cockpit.py`
- Test: `tests/unit/test_service_inbox_mapping.py`, `tests/integration/test_service_repository.py`

**Interfaces:**
- Produces:
  - Modelle `ServiceEventLog`, `ServiceInbox` (Spalten aus Global Constraints).
  - `inbox_kind(event: EventEnvelope) -> tuple[str, str | None] | None` – `(kind, ref_id)` oder `None`.
  - `class ServiceRepository(session: AsyncSession)` mit
    `async record(event: EventEnvelope, topic: str) -> bool` (True, wenn neu; schreibt Protokoll und ggf. Arbeitsliste, idempotent über `event_id` via `INSERT … ON CONFLICT DO NOTHING`),
    `async inbox(kind: str, status: str = "open") -> list[ServiceInbox]` (neueste zuerst),
    `async mark_done(event_id: str) -> None`,
    `async recent_log(limit: int = 30) -> list[ServiceEventLog]`,
    `async callback_details(callback_id: str) -> CallbackDetails | None`,
    `async person_contact(person_id: str) -> PersonContact | None`,
    `async stats() -> CockpitStats` (`open_callbacks`, `security`, `objections`, `log_entries`, `last_occurred_at`).
  - Pydantic-Modelle `CallbackDetails(name, phone, topic, preferred_time, contact_point, created_at)`, `PersonContact(name, phone)`, `CockpitStats` in `service_repository.py`.

- [ ] **Step 1: Failing tests schreiben**

```python
# tests/unit/test_service_inbox_mapping.py
def ev(t, payload): ...  # EventContext(...).new_event(t, payload, actor_type="tool", data_classification="internal")

def test_callback_maps_to_callback_with_ref():
    assert inbox_kind(ev("callback.requested", {"callback_id": "CB-1"})) == ("callback", "CB-1")

def test_security_events_map_to_security():
    for t in ("security.crisis.detected", "security.injection.detected",
              "security.foreign_profile.denied"):
        assert inbox_kind(ev(t, {"source": "rule"})) == ("security", None)

def test_only_saved_objection_drafts_map():
    assert inbox_kind(ev("document.saved", {"document_id": "D1", "kind": "objection_draft"})) \
        == ("objection", "D1")
    assert inbox_kind(ev("document.saved", {"document_id": "D2", "kind": "other"})) is None
    assert inbox_kind(ev("objection.draft.created", {"reasons": 1})) is None
    assert inbox_kind(ev("assistant.response.sent", {})) is None
```

```python
# tests/integration/test_service_repository.py  (pytestmark = integration, fixture `session`)
async def test_record_is_idempotent(session): ...      # record twice → True, False; 1 log row, 1 inbox row
async def test_callback_details_and_person_contact(session): ...  # seed data: a CallbackRequest for P005 → name/phone/topic/contact point
async def test_mark_done_moves_entry(session): ...     # inbox("callback") empty after mark_done, inbox("callback","done") has it
```
Alle Integrationstests löschen ihre Zeilen am Ende (eigene `event_id`/`callback_id` mit Präfix `TEST-`).

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_service_inbox_mapping.py`
Expected: FAIL (ImportError).

- [ ] **Step 3: Umsetzen** – Modelle, Migration `0002` (`down_revision = "0001"`), Repository. Dann Migration anwenden: `docker compose -f infra/compose/docker-compose.yml run --rm --build migration` (führt `migrate_and_seed.py` aus).

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit && .venv/bin/python -m pytest -q -m integration tests/integration/test_service_repository.py`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add packages/data_access infra/migrations/versions/0002_service_cockpit.py tests/unit/test_service_inbox_mapping.py tests/integration/test_service_repository.py
git commit -m "feat(data): service_event_log and service_inbox with repository"
```

### Task 3: Service-Worker

**Files:**
- Create: `apps/service_worker/__init__.py`, `__main__.py`, `settings.py`, `worker.py`
- Modify: `pyproject.toml` (Paket `apps/service_worker`, isort `service_worker`)
- Test: `tests/unit/test_service_worker.py`, `tests/integration/test_service_cockpit_happy_path.py`

**Interfaces:**
- Consumes: `ServiceRepository.record`, `EventEnvelope`, `Topic`.
- Produces:
  - `ServiceSettings(BaseSettings)`: `database_url: str`, `kafka_bootstrap: str = "localhost:9094"`, `service_group_id: str = "service-cockpit"` (env `.env`, `extra="ignore"`).
  - `parse(raw: bytes) -> EventEnvelope | None` (None bei ungültigem JSON/Schema, mit Warnung im Log).
  - `async process_batch(records: list[tuple[str, bytes]], session_factory) -> int` – je Datensatz `(topic, value)`: parsen, in eigener Transaktion `record`, Anzahl neuer Events zurück.
  - `async run(settings: ServiceSettings, stop: asyncio.Event | None = None) -> None` – Consumer auf alle `Topic`, `auto_offset_reset="earliest"`, `enable_auto_commit=False`, `getmany(timeout_ms=500)`, nach `process_batch` `commit()`; endet, wenn `stop` gesetzt ist.
  - `python -m service_worker` ruft `asyncio.run(run(ServiceSettings()))`.

- [ ] **Step 1: Failing tests schreiben**

```python
# tests/unit/test_service_worker.py  — fake session_factory with an in-memory repo double
def test_parse_rejects_garbage():
    assert parse(b"not json") is None and parse(b'{"x": 1}') is None

async def test_duplicate_delivery_is_recorded_once(fake_factory):
    raw = valid_event_bytes("callback.requested", {"callback_id": "CB-1"})
    assert await process_batch([("domain-events", raw), ("domain-events", raw)], fake_factory) == 1

async def test_garbage_is_skipped_and_rest_processed(fake_factory):
    good = valid_event_bytes("assistant.response.sent", {})
    assert await process_batch([("customer-interactions", b"{"),
                                ("customer-interactions", good)], fake_factory) == 1
```

```python
# tests/integration/test_service_cockpit_happy_path.py  (pytestmark = integration)
async def test_callback_reaches_cockpit(session, settings):
    # 1. CallbackRequest TEST-CB-<hex> für P005 + Anlaufstelle aus dem Seed anlegen (commit)
    # 2. callback.requested mit callback_id über KafkaEventPublisher senden
    # 3. run(ServiceSettings(..., service_group_id="service-cockpit-test-<hex>"), stop) als Task,
    #    warten bis ServiceRepository.inbox("callback") den Eintrag enthält (max. 15 s), stop
    # 4. callback_details(ref_id) liefert Name und Telefon von P005
    # 5. aufräumen: Inbox-, Log- und Callback-Zeilen mit diesen IDs löschen

async def test_worker_catches_up_after_downtime(session, settings):
    # Worker (eigene Test-Group) einmal laufen lassen und stoppen; dann 3 Events senden,
    # während er steht; erneut starten → alle 3 event_ids im service_event_log; aufräumen
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_service_worker.py`
Expected: FAIL (ImportError `service_worker`).

- [ ] **Step 3: Umsetzen** wie unter Interfaces.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit && .venv/bin/python -m pytest -q -m integration tests/integration/test_service_cockpit_happy_path.py`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/service_worker pyproject.toml tests/unit/test_service_worker.py tests/integration/test_service_cockpit_happy_path.py
git commit -m "feat(worker): service-cockpit consumer group writes inbox and event log"
```

### Task 4: Service-Cockpit (Streamlit)

**Files:**
- Create: `apps/service_cockpit/__init__.py`, `app.py`, `data.py`
- Modify: `pyproject.toml` (Paket, isort), `apps/streamlit_ui/theme.py` nur falls Stile ergänzt werden müssen
- Test: `tests/unit/test_service_cockpit.py`

**Interfaces:**
- Consumes: `ServiceRepository` (alle Lesemethoden, `mark_done`), `inject_styles` aus `streamlit_ui.theme`.
- Produces:
  - `class CockpitData(Protocol)` mit synchronen Methoden `stats()`, `inbox(kind, status="open")`, `recent_log(limit=30)`, `callback_details(ref_id)`, `person_contact(person_id)`, `mark_done(event_id)`; Implementierung `DbCockpitData(database_url)` (ruft das async Repository über `asyncio.run` auf).
  - `get_data() -> CockpitData` in `app.py` (von Tests per `monkeypatch` ersetzt, wie `get_client` in der Chat-App).
  - Container-Keys: `callback-<event_id>`, `tech-cockpit`; Knopf-Keys `done-<event_id>`.

- [ ] **Step 1: Failing tests schreiben**

```python
# tests/unit/test_service_cockpit.py  — FakeData implements CockpitData in memory
def test_open_callback_card_shows_details(monkeypatch):
    # FakeData mit einem callback-Eintrag und CallbackDetails(name="Erika Muster", phone="0151 …")
    at = AppTest.from_file(COCKPIT).run()
    assert not at.exception and any("Erika Muster" in m.value for m in at.markdown)
    assert any(b.label == "Erledigt" for b in at.button)

def test_callback_without_row_shows_loading(monkeypatch):
    # callback_details → None
    assert any("Details werden geladen" in m.value for m in at.markdown)

def test_mark_done_calls_data(monkeypatch):
    # Klick auf "Erledigt" → FakeData.done == [event_id]

def test_crisis_shows_person_injection_stays_anonymous(monkeypatch):
    # security-Einträge: crisis mit person_contact → Name sichtbar; injection → kein Name,
    # Gesprächs-ID sichtbar

def test_empty_database_shows_empty_states(monkeypatch):
    # alles leer → "Keine offenen Rückrufe", kein exception

def test_tech_box_present(monkeypatch):
    # "tech-cockpit" in block_keys(at.main); Text enthält "service-cockpit"
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_service_cockpit.py`
Expected: FAIL (Datei fehlt).

- [ ] **Step 3: Umsetzen** nach Spec § 7: Titel „Service-Cockpit“, drei Kennzahlen, Abschnitte Offene Rückrufe (Karten), Erledigte Rückrufe (Expander), Sicherheits-Hinweise, Widerspruchs-Entwürfe, Live-Lagebild (Zeit · Topic · Klartext), Technik-Box. Inhalt in `st.fragment(run_every=3)`; `set_page_config(page_title="Service-Cockpit", page_icon=":material/support_agent:", layout="wide")`.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/service_cockpit pyproject.toml tests/unit/test_service_cockpit.py
git commit -m "feat(cockpit): service cockpit for callbacks, security hints and event feed"
```

### Task 5: Betrieb – Compose, Reset, Demo-Check, Doku

**Files:**
- Modify: `infra/compose/docker-compose.yml`, `Makefile`, `infra/seed/reset_demo.py`, `README.md`, `docs/architecture.md`
- Test: `tests/integration/test_reset_demo.py` (erweitern)

**Interfaces:**
- Produces: Dienste `service-worker` (`command: ["python", "-m", "service_worker"]`, `environment: *app-env`, `depends_on`: kafka healthy, postgres healthy, migration completed_successfully, `restart: unless-stopped`) und `service-cockpit` (`streamlit run apps/service_cockpit/app.py --server.port=8502 …`, Port `8502:8502`, Healthcheck wie `streamlit-ui`). `reset_demo` löscht nach dem Neuanlegen der Topics die Consumer-Group `service-cockpit` (`AIOKafkaAdminClient.delete_consumer_groups`, „nicht vorhanden“ ignorieren). Make-Ziele: `reset-demo` = `$(COMPOSE) stop service-worker` → bisheriger Reset → `$(COMPOSE) start service-worker`; `demo-check` = `uv run pytest -m integration tests/integration/test_service_cockpit_happy_path.py -q`.

- [ ] **Step 1: Failing test** – in `test_reset_demo.py`: nach dem Reset existiert die Group `service-cockpit` nicht mehr (`list_consumer_groups`).
- [ ] **Step 2:** `.venv/bin/python -m pytest -q -m integration tests/integration/test_reset_demo.py` → FAIL.
- [ ] **Step 3: Umsetzen**, dann `make up` (baut und startet alles).
- [ ] **Step 4: Prüfen**
  Run: `.venv/bin/python -m pytest -q -m integration tests/integration/test_reset_demo.py && make demo-check && docker compose -f infra/compose/docker-compose.yml ps`
  Expected: Tests PASS; `service-worker` läuft, `service-cockpit` ist `healthy`; `curl -s -o /dev/null -w "%{http_code}" localhost:8502` liefert 200.
- [ ] **Step 5: Commit**

```bash
git add infra/compose/docker-compose.yml Makefile infra/seed/reset_demo.py README.md docs/architecture.md tests/integration/test_reset_demo.py
git commit -m "feat(ops): run service worker and cockpit, demo-check, reset clears consumer group"
```

### Task 6: E2E über den Chat und Demo-Skript

**Files:**
- Create: `tests/end_to_end/test_service_cockpit_e2e.py`, `docs/kafka/demo_kafka.md`, `docs/kafka/README.md`

**Interfaces:**
- Consumes: Helfer aus `tests/integration/conftest.py` (`care_flow_until_pending`) und `tests/end_to_end/conftest.py` (`confirm`), `ServiceRepository`.

- [ ] **Step 1: E2E-Test schreiben** – `test_confirmed_callback_appears_in_cockpit` (`pytestmark = e2e`): Pflege-Flow bis zur Bestätigung, `confirm(... "approve")`, dann max. 20 s warten, bis `ServiceRepository.inbox("callback")` einen Eintrag mit `conversation_id` dieses Gesprächs enthält und `callback_details` den Namen von P005 liefert.
- [ ] **Step 2: Laufen lassen**
  Run: `.venv/bin/python -m pytest -q -m e2e tests/end_to_end/test_service_cockpit_e2e.py`
  Expected: PASS (braucht OpenRouter-Key und laufenden Stack mit `service-worker`). Ohne Key: als übersprungen melden, nicht als bestanden.
- [ ] **Step 3: Demo-Skript** `docs/kafka/demo_kafka.md` im Stil von `docs/demo_script.md` (Englisch für Regieanweisungen, Deutsch für Getipptes): Vorbereitung (`make up`, `make demo-check`, `make reset-demo`; Tabs 8501, 8502, 8080), dann Spec § 9 Schritte 1–5 mit Zeitangaben und den genauen Eingaben aus `care_flow_until_pending`, Abschnitt „If something goes wrong“ (Worker-Logs, `make demo-check`, Lag in Kafbat). `docs/kafka/README.md`: was in dem Ordner liegt, Platzhalter für den Folien-Link.
- [ ] **Step 4: Demo-Skript einmal selbst durchgehen** gegen den laufenden Stack (Schritte 1–5), Abweichungen im Skript korrigieren.
- [ ] **Step 5: Commit**

```bash
git add tests/end_to_end/test_service_cockpit_e2e.py docs/kafka/demo_kafka.md docs/kafka/README.md
git commit -m "docs(kafka): demo script and end-to-end test of the cockpit happy path"
```

### Task 7: Vortrag (Slides auf claude.ai)

- [ ] **Step 1:** Slides-Artefakt nach Spec § 10 anlegen (Deutsch, Blau/Weiß): Teil 1 genau 3 Folien, Teil 2 mit echten Namen aus dem Code (Topics, Event mit `summary` und Headern als Beispiel aus Kafbat, Consumer-Group, Lag), Abschluss „Was noch fehlt“.
- [ ] **Step 2:** Link in `docs/kafka/README.md` eintragen, Hinweis, dass das PDF als `docs/kafka/kafka_vortrag.pdf` abgelegt wird.
- [ ] **Step 3: Commit**

```bash
git add docs/kafka/README.md
git commit -m "docs(kafka): link to the talk"
```
