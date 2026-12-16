# Phase 2: Datenänderungen mit Kafka nachverfolgen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eine Person ändert im Chat ihre Adresse. Die Änderung ist über Kafka bis zur auslösenden Nachricht nachvollziehbar, übersteht einen Kafka-Ausfall und wird Kollegen am 02.12.2026 live vorgeführt.

**Architecture:** Die API schreibt **alle** Events in die Tabelle `audit_outbox`. Bei schreibenden Tools geschieht das in derselben Transaktion wie die Fachänderung. Der neue Dienst `outbox-worker` sendet die Events der Reihe nach an Kafka. `service-worker` baut daraus wie bisher das Lesemodell. Das Cockpit zeigt die Datenänderung mit Vorher/Nachher und der Event-Spur.

**Tech Stack:** Python 3.13, aiokafka, SQLAlchemy async + Alembic, LangGraph, Streamlit 1.66.1, pytest, Docker Compose. Keine neuen Abhängigkeiten.

**Spec:** `docs/krankenkassenapp_prototyp_gesamtspezifikation_v2.md` (§ 5.4, 5.5, 6, 9 Phase 2, Story 7). Ergänzend gilt `docs/superpowers/specs/2026-11-17-kafka-service-cockpit-design.md`.

## Reihenfolge bis zum Vortrag

| Block | Tasks | Ergebnis |
|---|---|---|
| **A – nötig für den Vortrag** | 1–7 | Outbox, Idempotenz, Stammdaten, Cockpit, Ausfalltest, Demo-Skript und Doku |
| **Freeze** | 8 | Folien angepasst, Generalprobe bestanden. Danach bis zum Vortrag kein Code mehr. |
| **B – Rest von Phase 2, nach dem Vortrag** | 9–10 | Profilgedächtnis mit Zustimmung |

Phase 2 ist erst nach Block B abgenommen. Der Vortrag braucht nur Block A und den Freeze.

## Entscheidungen (bitte beim Review prüfen)

1. **Alle API-Events laufen über die Outbox, nicht nur die Events schreibender Tools.** Sonst wartet der Chat bei einem Kafka-Ausfall bis zu 5 s je Event, und der Anfang der Kette (`customer.message.received`) geht verloren. Das verletzt die Abnahme „Ein Ausfall von Kafka verliert kein Ereignis“.
2. **Keine Vorher-/Nachher-Werte in Kafka.** Die Spec (Story 7) will beide Zustände in Kafbat nachvollziehen. Das Cockpit-Design verbietet Personendaten in Kafka. Das neuere Design hat Vorrang: Das Event trägt `change_id`, `field` und `changed_parts`, die Werte stehen in `master_data_history`. Das Cockpit verbindet beides über die `change_id`.
3. **Der Versicherungsstatus lässt sich anzeigen, aber nicht im Chat ändern.** Jeder Wechsel braucht einen Nachweis. Der Assistent nennt den nächsten Schritt.
4. **PLZ und Bundesland:** Eine vereinfachte Präfixtabelle (Task 3) bestimmt das Bundesland, das der Rückruf-Ablauf braucht. Andere PLZ lehnt der Prototyp verständlich ab.
5. **Profilgedächtnis noch ohne ChromaDB:** In Phase 2 liest niemand `profile_context`. Außerdem laufen Embeddings ohne Zero-Data-Retention über OpenRouter. Die Fakten liegen daher nur in PostgreSQL; Chroma folgt mit dem ersten Leser in Phase 3.
6. **Das Cockpit liest die Anzahl wartender Outbox-Einträge direkt aus Postgres.** Diese Betriebskennzahl kann nicht aus Kafka kommen, wenn Kafka steht. Sie enthält keine Personendaten.

## Global Constraints

- Keine Personendaten in Kafka, auch nicht in `summary` oder Headern: Namen, Kontaktdaten, Adressteile, Geschlechtseintrag, Versicherungsstatus, Profilwerte, Nachrichten- und Bestätigungstexte. Wie bisher erlaubt: die fiktive `insured_person_id` im Umschlag.
- Nur `PRIVATE_DATA` erhält Stammdaten. Personen-IDs kommen aus `ToolCallContext`, nie aus Tool-Argumenten.
- Jede Änderung braucht eine eigene Bestätigung. `idempotency_key` = `confirmation_id`.
- Topics (6, je 1 Partition), Schlüssel (`conversation_id`), Header und `event_version = 1` bleiben unverändert.
- Zustellung ist „mindestens einmal“. Consumer erkennen Duplikate an der `event_id`. Niemals „exactly once“ behaupten.
- Es läuft genau eine Instanz des `outbox-worker`. Nur er sendet Events der App an Kafka. Im laufenden Betrieb hängt die Chat-App weder von Kafka noch von Workern oder Cockpit ab. Nur beim ersten Start braucht der Dienst `migration` Kafka, um die Topics anzulegen.
- Sichtbare App-Texte sind deutsch und stehen in `locales/de.json` (Cockpit: im Code wie bisher). Code-Kommentare sind englisch.
- Testereignisse gegen den laufenden Stack tragen `source_service="demo-check"` und eine `conversation_id` mit Präfix `TEST-`. Tests räumen ihre Zeilen auf.
- Nach jedem Task: `.venv/bin/python -m pytest -q` (Ausgangsstand: 316 passed) und `.venv/bin/ruff check .` ohne Fehler.
- Branch: `phase2-datenaenderung` von `main`. Der alte lokale Branch `phase2` bleibt unberührt. Commits enden mit der Attribution aus der Session.

## Review Focus

1. „Meine Mutter ist umgezogen“ → Die Adresse der angemeldeten Person bleibt unverändert, es gibt keine Bestätigung. Test in Task 4.
2. Die Person wechselt nach der Adressänderung zur Pflege → Keine Nachricht aus dem Stammdaten-Ablauf erreicht ein Cloud-Modell. Test in Task 4.
3. Der Wert ändert sich zwischen Anzeige und Bestätigung, z. B. in einem zweiten Tab → `stale_value`, nichts wird überschrieben. Test in Task 3.
4. Eine schreibende Transaktion wird zurückgerollt → Das nächste Event verweist per `causation_id` nicht auf ein nie gesendetes Event. Test in Task 2.
5. Nach einer Ablehnung beginnt die Person eine neue, unvollständige Änderung → Alte Entwurfswerte werden nicht übernommen. Test in Task 4.

## Dateien im Überblick

| Datei | Aufgabe |
|---|---|
| `packages/data_access/outbox.py` | Events in `audit_outbox` schreiben, lesen und zählen |
| `apps/outbox_worker/` | Outbox-Einträge der Reihe nach an Kafka senden |
| `packages/agent_graphs/tools/confirmed_write.py` | Gemeinsames Muster: Idempotenz, Transaktion, Outbox |
| `packages/domain/master_data.py` | Feldregeln und Vorher-Nachher-Zeilen, ohne I/O |
| `packages/data_access/master_data_repository.py` | Stammdaten lesen und ändern, Historie schreiben |
| `packages/tool_contracts/master_data.py`, `packages/agent_graphs/tools/master_data.py` | Verträge und Implementierung der drei Tools |
| `packages/agent_graphs/subgraphs/master_data_change.py` | Chat-Ablauf |
| `infra/migrations/versions/0003_…` bis `0006_…` | Je Task mit Schemaänderung eine Migration |
| `docs/demo_script.md` | **Das** Skript für den Vortrag |
| `docs/kafka/README.md` | Kafka-Leitfaden für Kollegen |

---

## Block A – nötig für den Vortrag

### Task 1: Transactional Outbox und Outbox-Worker

**Files:**
- Create: `packages/data_access/outbox.py`, `infra/migrations/versions/0003_audit_outbox.py`, `apps/outbox_worker/{__init__,__main__,settings,worker}.py`
- Modify: `packages/data_access/{models,__init__}.py`, `packages/event_contracts/{publishers,__init__}.py`, `apps/orchestrator_api/{bootstrap,state}.py`, `pyproject.toml` (Wheel-Paket und isort), `infra/compose/docker-compose.yml`, `Makefile`
- Test: `tests/unit/test_outbox.py`

**Interfaces:**
- Produces:
  - Modell `AuditOutbox` (`audit_outbox`): `id` (BigInteger, unter SQLite Integer; autoincrement, PK), `event_id` (Text, unique), `event_type` (Text), `envelope` (`JsonType`), `created_at` (timestamptz, `now()`), `published_at` (timestamptz, nullable, Index), `attempts` (Integer, Default 0), `last_error` (Text, nullable; nur der Name der Fehlerklasse).
  - `class TransactionalEventPublisher(EventPublisher, Protocol)` mit `within(self, session: Any) -> EventPublisher`. `InMemoryEventPublisher.within` gibt `self` zurück. `GraphDeps.publisher` und `ToolCallContext.publisher` bekommen diesen Typ.
  - `OutboxEventPublisher(session_factory)`: `publish(event)` speichert mit eigenem Commit. `within(session).publish(event)` macht nur `add` + `flush`, der Aufrufer committet. Beide prüfen vorher `topic_for(event.event_type)`. `KeyError` und `SQLAlchemyError` werden zu `EventPublishError`.
  - `OutboxRepository(session)`: `async next_pending() -> AuditOutbox | None` (kleinste `id` mit `published_at IS NULL`, `with_for_update()` **ohne** `skip_locked`, damit die Reihenfolge bleibt), `async pending_count() -> int`.
  - `KafkaEventPublisher(bootstrap: str, send_timeout_s: float | None = SEND_TIMEOUT_S)`; der Producer nutzt `acks="all"`.
  - `OutboxSettings`: `database_url: str`, `kafka_bootstrap: str = "localhost:9094"`, sonst wie `ServiceSettings`.
  - `async publish_next(session_factory, publisher: EventPublisher) -> Literal["published", "empty", "failed"]`
  - `async run(settings: OutboxSettings, stop: asyncio.Event | None = None) -> None`

- [ ] **Step 1: Branch anlegen:** `git switch -c phase2-datenaenderung`

- [ ] **Step 2: Failing tests schreiben** (`pytestmark = unit`). Fixture `factory`: SQLite mit `StaticPool` wie in `GraphEnv.create`. Helfer: `event(n)` erzeugt `customer.message.received` mit `{"chars": n}`, `rows(factory)` liefert alle Outbox-Zeilen nach `id`.

```python
async def test_publish_stores_full_envelope(factory):
    e = event(1)
    await OutboxEventPublisher(factory).publish(e)
    [row] = await rows(factory)
    assert EventEnvelope.model_validate(row.envelope) == e and row.published_at is None

async def test_within_rolls_back_with_callers_transaction(factory):
    with pytest.raises(RuntimeError):
        async with factory() as s, s.begin():
            await OutboxEventPublisher(factory).within(s).publish(event(1))
            raise RuntimeError
    assert await rows(factory) == []

async def test_unknown_event_type_never_enters_outbox(factory):
    bad = event(1).model_copy(update={"event_type": "foo.bar"})
    with pytest.raises(EventPublishError):
        await OutboxEventPublisher(factory).publish(bad)
    assert await rows(factory) == []

async def test_outage_keeps_events_and_order(factory):
    sent, kafka = [event(1), event(2)], InMemoryEventPublisher()
    for e in sent:
        await OutboxEventPublisher(factory).publish(e)
    kafka.fail = True
    assert await publish_next(factory, kafka) == "failed"
    first = (await rows(factory))[0]
    assert (first.attempts, first.last_error, first.published_at) == (1, "EventPublishError", None)
    kafka.fail = False
    assert [await publish_next(factory, kafka) for _ in range(3)] == \
        ["published", "published", "empty"]
    assert [e.event_id for e in kafka.events] == [e.event_id for e in sent]
```

- [ ] **Step 3: Tests schlagen fehl**
  Run: `.venv/bin/python -m pytest -q tests/unit/test_outbox.py`
  Expected: FAIL (ImportError `data_access.outbox`)

- [ ] **Step 4: Outbox umsetzen:** Modell, Migration `0003` (`down_revision = "0002"`), Publisher, Repository und `publish_next`. `publish_next` nutzt genau eine Transaktion je Event: Zeile sperren, senden, dann `published_at` setzen. Bei `EventPublishError` werden stattdessen `attempts` und `last_error` gespeichert.

- [ ] **Step 5: `run` umsetzen:**
  - Den Producer mit `KafkaEventPublisher(settings.kafka_bootstrap, send_timeout_s=None)` erstellen. Ohne Abbruch nach 5 s sammeln sich während eines Ausfalls keine Kopien desselben Events im Producer.
  - Schlägt `start()` fehl: `stop()` aufrufen, 2 s warten, erneut versuchen.
  - Nach `empty` 0,5 s warten, nach `failed` 2 s. Bei Datenbankfehlern beendet sich der Prozess, Compose startet ihn neu.
  - Je Versand loggen: `outbox_published` mit `event_type`, `outbox_id` und `attempts`, nie den Inhalt.

- [ ] **Step 6: API umstellen:** `bootstrap.py` nutzt `OutboxEventPublisher(session_factory)`. Kafka-Start, `publisher.stop` und `kafka_ok` entfallen. Der Schlüssel `kafka` entfällt in der Readiness und in `_always_ready`.

- [ ] **Step 7: Betrieb anpassen:** Compose-Dienst `outbox-worker` wie `service-worker`, aber mit `["python", "-m", "outbox_worker"]`. `reset-demo` stoppt beide Worker vor dem Reset und startet danach beide mit `up -d --no-deps outbox-worker service-worker`.

- [ ] **Step 8: Prüfen**
  Run: `.venv/bin/python -m pytest -q && make up && docker compose -f infra/compose/docker-compose.yml ps outbox-worker && curl -s localhost:8000/health/ready`
  Expected: alle Tests PASS, `outbox-worker` läuft, `"ready":true`, kein Schlüssel `kafka`

- [ ] **Step 9: Commit:** `git add -A packages apps infra tests pyproject.toml Makefile && git commit -m "feat(outbox): store all API events transactionally and publish them with outbox-worker"`

### Task 2: Einheitliches Idempotenzmuster

**Files:**
- Create: `packages/agent_graphs/tools/confirmed_write.py`
- Modify: `packages/agent_graphs/tools/{care,notice}.py`, `packages/agent_graphs/confirmation.py` (`result_text`), `packages/tool_contracts/{care,notice}.py` (`error_codes`), `packages/event_contracts/{topics,summaries}.py`
- Test: `tests/unit/test_confirmed_write.py`, `tests/integration/{test_callback_tx,test_objection_save_tx}.py`

**Interfaces:**
- Consumes: `TransactionalEventPublisher.within` (Task 1).
- Produces:
  - `@dataclass(frozen=True) class WriteEvent: event_type: str; payload: dict; data_classification: str`
  - `async confirmed_write[T](ctx: ToolCallContext, tool_name: str, find_existing: Callable[[AsyncSession, str], Awaitable[T | None]], write: Callable[[AsyncSession, str], Awaitable[tuple[T, list[WriteEvent]]]]) -> T`
  - Event `tool.execution.replayed` (Topic `tool-executions`), Text „Wiederholung erkannt: {tool_name} – nichts doppelt ausgeführt“.
  - Fehlercodes `confirmation_required`, `audit_unavailable`, `write_failed`. Die letzten beiden führen in `result_text` zu `errors.write_failed`.

- [ ] **Step 1: Failing tests schreiben** mit derselben SQLite-Fixture. `write_case` legt einen `Case` für P001 mit dem Schlüssel an und liefert `(case_id, [WriteEvent("document.saved", {"case_id": case_id}, "internal")])`; `find_case` sucht ihn über den Schlüssel. `ctx` nutzt `InMemoryEventPublisher`, `idempotency_key="k1"` und `events.last_event_id="before"`.

```python
async def test_replay_returns_existing_and_is_logged(ctx):
    a = await confirmed_write(ctx, "demo", find_case, write_case)
    b = await confirmed_write(ctx, "demo", find_case, write_case)
    assert a == b and await count_cases(ctx) == 1
    assert [e.event_type for e in ctx.publisher.events] == \
        ["document.saved", "tool.execution.replayed"]
    assert {e.idempotency_key for e in ctx.publisher.events} == {"k1"}

async def test_failed_audit_rolls_back_and_restores_causation(ctx):
    ctx.publisher.fail = True
    with pytest.raises(ToolError) as exc:
        await confirmed_write(ctx, "demo", find_case, write_case)
    assert exc.value.code == "audit_unavailable" and await count_cases(ctx) == 0
    assert ctx.events.last_event_id == "before"

async def test_without_confirmation_nothing_is_written(ctx):
    ctx.idempotency_key = None
    with pytest.raises(ToolError) as exc:
        await confirmed_write(ctx, "demo", find_case, write_case)
    assert exc.value.code == "confirmation_required" and await count_cases(ctx) == 0
```

- [ ] **Step 2: Tests schlagen fehl**
  Run: `.venv/bin/python -m pytest -q tests/unit/test_confirmed_write.py`
  Expected: FAIL (ImportError)

- [ ] **Step 3: `confirmed_write` umsetzen.** Reihenfolge und Wiederherstellung sind verbindlich:

```python
key = ctx.idempotency_key
if not key:
    raise ToolError("confirmation_required")
before = ctx.events.last_event_id
try:
    async with ctx.session_factory() as s, s.begin():
        if s.get_bind().dialect.name == "postgresql":  # one execution per key at a time
            await s.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(key, 0))))
        result = await find_existing(s, key)
        replayed = result is not None
        if not replayed:
            result, events = await write(s, key)
            for e in events:
                await emit(ctx.events, ctx.publisher.within(s), e.event_type, e.payload,
                           actor_type="tool", data_classification=e.data_classification,
                           required=True, tool_name=tool_name, idempotency_key=key,
                           confirmation_reference=key)
except BaseException as exc:  # includes cancellation by the tool timeout
    ctx.events.last_event_id = before
    if isinstance(exc, EventPublishError):
        raise ToolError("audit_unavailable") from exc
    if isinstance(exc, SQLAlchemyError):
        raise ToolError("write_failed") from exc
    raise
```

  Danach bei `replayed` das Event `tool.execution.replayed` mit leerem Payload, `tool_name` und `idempotency_key` senden (nicht `required`), dann `result` zurückgeben.

- [ ] **Step 4: Bestehende Tools umstellen:** `request_callback_impl` und `create_objection_draft_impl` nutzen `confirmed_write`. Ergebnisse, Statuswerte und Prüfungen bleiben gleich. Die alten Docstrings zum Senden vor dem Commit werden ersetzt. Beide Integrationstests erwarten bei der Wiederholung zusätzlich `tool.execution.replayed`.

- [ ] **Step 5: Parallelen Doppelklick testen:** `test_callback_tx.py::test_parallel_retry_creates_one_callback` ruft das Tool mit `conf-1` zweimal über `asyncio.gather` auf, je mit eigenem `EventContext` (`dataclasses.replace`). Erwartet werden die Status `{"requested", "already_requested"}` und genau eine Zeile.

- [ ] **Step 6: Prüfen**
  Run: `.venv/bin/python -m pytest -q && .venv/bin/python -m pytest -q -m integration tests/integration/test_callback_tx.py tests/integration/test_objection_save_tx.py`
  Expected: alle PASS

- [ ] **Step 7: Commit:** `git add packages tests && git commit -m "refactor(tools): one idempotent confirmed_write for all side effects"`

### Task 3: Stammdaten – Regeln, Historie und Tools

**Files:**
- Create: `packages/domain/master_data.py`, `packages/data_access/master_data_repository.py`, `packages/tool_contracts/master_data.py`, `packages/agent_graphs/tools/master_data.py`, `infra/migrations/versions/0004_master_data.py`
- Modify: `packages/data_access/{models,__init__}.py`, `packages/domain/enums.py`, `packages/model_gateway/policy.py`, `packages/agent_graphs/tools/__init__.py`, `packages/event_contracts/{topics,summaries}.py`, `infra/seed/dataset.py`, `tests/integration/conftest.py`
- Test: `tests/unit/test_master_data.py`, `tests/integration/test_master_data_tx.py`

**Interfaces:**
- Consumes: `confirmed_write`, `WriteEvent` (Task 2), `OutboxEventPublisher` (Task 1).
- Produces (Domain):
  - `MasterDataField(StrEnum)`: `address`, `gender_entry`, `insurance_status`.
  - Pydantic-Schemas je Feld mit `extra="forbid"`: `AddressValue(street, postal_code, city)`, `GenderEntryValue(value)`, `InsuranceStatusValue(value)`. `street` enthält die Hausnummer.
  - Alle Werte werden als `dict[str, str]` übergeben: Adresse mit `street`, `postal_code`, `city`, sonst mit `value`.
  - `ChangeCheck(BaseModel)`: `field`, `status: Literal["valid", "incomplete", "invalid", "unchanged", "not_allowed"]`, `missing: list[str] = []`, `code: str | None = None`, `before: dict[str, str]`, `after: dict[str, str] = {}`.
  - `check_change(field: MasterDataField, proposed: dict[str, str | None], current: dict[str, str]) -> ChangeCheck`
  - `region_for(postal_code: str) -> str | None`
  - `comparison_rows(field: MasterDataField, before: dict[str, str], after: dict[str, str]) -> list[dict[str, str]]` mit den Schlüsseln `Angabe`, `Bisher`, `Neu`. Beschriftungen: Straße und Hausnummer, Postleitzahl, Ort, Geschlechtseintrag, Versicherungsstatus.
- Produces (Daten):
  - `InsuredPerson.gender_entry` und `.insurance_status`: Text, not null, Python- **und** Server-Default `keine Angabe` bzw. `pflichtversichert`. Die Seed-Klasse `Person` bekommt dieselben Defaults am Ende; P001: `männlich`, P005: `weiblich`.
  - Modell `MasterDataHistory` (`master_data_history`): `id` (`MD-<10 hex>`, PK), `person_id` (FK, Index), `field`, `old_value`, `new_value` (`JsonType`), `valid_from` (Date, ab wann der neue Wert gilt), `changed_at` (timestamptz, `now()`), `idempotency_key` (Text, unique).
  - `MasterDataRepository(session)`: `async current(person_id, *, lock=False) -> dict[MasterDataField, dict[str, str]] | None` (`lock` sperrt die Personenzeile mit `FOR UPDATE`), `async apply(person_id, check: ChangeCheck, today: date, key: str) -> MasterDataHistory`, `async find_by_key(person_id, key) -> MasterDataHistory | None`. Bei einer Adresse setzt `apply` für die aktuelle `home`-Adresse `valid_to=today` und legt eine neue (`AD-<10 hex>`, `valid_from=today`, Region aus `region_for`) an.
- Produces (Tools):
  - `UseCase.MASTER_DATA_CHANGE = "master_data_change"`. Policy: Rollen `answer` und `extract` → `PRIVATE_DATA`, die drei Tools erlaubt, keine `cloud_fields`, `confirmation_tools={"update_master_data"}`, 60 s.
  - `get_insured_profile` (keine Argumente) → `{"values": {feld: werte}}`
  - `validate_master_data_change(field, proposed)` → `ChangeCheck`
  - `update_master_data(field, proposed, expected)` → `MasterDataChanged(change_id, field, status: "changed" | "already_changed", before, after)`. Klassifikation `personal`, Fehlercodes `stale_value`, `invalid_change`, `unknown_person` sowie die drei Codes aus Task 2.
  - Events: `master_data.current.loaded` und `master_data.validation.completed` (Topic `tool-executions`), `master_data.change.requested` und `master_data.changed` (Topic `domain-events`).

| Regel | Ergebnis |
|---|---|
| Adressteil fehlt | `incomplete`, `missing` aus `street`, `postal_code`, `city` |
| Straße endet nicht auf eine Hausnummer (`\d+\s?[a-zA-Z]?([-/]\d+\s?[a-zA-Z]?)?$`) | `incomplete`, `missing=["house_number"]` |
| PLZ hat nicht genau 5 Ziffern | `invalid`, `postal_code_format` |
| `region_for` kennt die PLZ nicht | `invalid`, `postal_code_not_supported` |
| Geschlechtseintrag fehlt | `incomplete`, `missing=["value"]` |
| Geschlechtseintrag nicht in `weiblich`, `männlich`, `divers`, `keine Angabe` | `invalid`, `unknown_gender_entry` |
| Wert nach Trimmen, Zusammenfassen von Leerzeichen und `casefold` gleich | `unchanged` |
| Versicherungsstatus | immer `not_allowed`, `proof_required` |

PLZ-Präfixe: 10, 12, 13 Berlin · 20, 22 Hamburg · 80, 81, 90 Bayern · 44, 50, 51 Nordrhein-Westfalen · 01, 04 Sachsen · 70 Baden-Württemberg · 30 Niedersachsen · 55 Rheinland-Pfalz.

- [ ] **Step 1: Failing Unit-Tests schreiben**

```python
OLD = {"street": "Lindenstraße 4", "postal_code": "10115", "city": "Berlin"}
NEW = {"street": "Rosenweg 8", "postal_code": "04109", "city": "Leipzig"}
A = MasterDataField.ADDRESS

@pytest.mark.parametrize(("patch", "status", "missing", "code"), [
    ({}, "valid", [], None),
    ({"city": None}, "incomplete", ["city"], None),
    ({"street": "Rosenweg"}, "incomplete", ["house_number"], None),
    ({"postal_code": "4109"}, "invalid", [], "postal_code_format"),
    ({"postal_code": "99999"}, "invalid", [], "postal_code_not_supported"),
])
def test_address_rules(patch, status, missing, code):
    check = check_change(A, NEW | patch, OLD)
    assert (check.status, check.missing, check.code) == (status, missing, code)

def test_same_address_is_unchanged():
    assert check_change(A, OLD | {"street": " lindenstraße  4 "}, OLD).status == "unchanged"

def test_status_and_gender_rules():
    status = check_change(MasterDataField.INSURANCE_STATUS, {"value": "familienversichert"},
                          {"value": "pflichtversichert"})
    assert (status.status, status.code) == ("not_allowed", "proof_required")
    gender = check_change(MasterDataField.GENDER_ENTRY, {"value": "unbekannt"},
                          {"value": "divers"})
    assert gender.code == "unknown_gender_entry"

def test_region_and_comparison():
    assert region_for("04109") == "Sachsen" and region_for("99999") is None
    assert comparison_rows(A, OLD, NEW)[0] == {
        "Angabe": "Straße und Hausnummer", "Bisher": "Lindenstraße 4", "Neu": "Rosenweg 8"}
```

- [ ] **Step 2: Failing Integrationstests schreiben.** Die Fixture `md_ctx` legt eine Person `TEST-<hex>` mit Adresse `OLD` an und nutzt den echten `OutboxEventPublisher`. Ein `EventContext`-Subtyp setzt in jedem Event `source_service="demo-check"`. Er liegt als `DemoCheckContext` in `tests/support/kafka.py` und ersetzt auch `_TestContext` im Happy-Path-Test. Die Fixture löscht am Ende Person, Adressen, Historie und Outbox-Zeilen. `update(ctx, key)` ruft das Tool mit `NEW` und `expected=OLD` auf.

```python
async def test_change_history_and_outbox_are_saved_together(md_ctx):
    out = await update(md_ctx, "TEST-1")
    old, new = await home_addresses(md_ctx)  # ordered: ended row first, current row last
    assert old.valid_to == md_ctx.today and (new.valid_to, new.region) == (None, "Sachsen")
    h = await history(md_ctx, out.change_id)
    assert (h.old_value, h.new_value) == (OLD, NEW)
    requested, changed = await outbox_events(md_ctx)
    assert (requested.event_type, changed.event_type) == \
        ("master_data.change.requested", "master_data.changed")
    assert changed.causation_id == requested.event_id
    assert changed.payload == {"change_id": out.change_id, "field": "address",
                               "changed_parts": ["city", "postal_code", "street"]}
    assert not any(v in changed.summary for v in [*OLD.values(), *NEW.values()])

async def test_outbox_failure_leaves_master_data_unchanged(md_ctx):
    md_ctx.publisher = failing_publisher()  # InMemoryEventPublisher with fail = True
    with pytest.raises(ToolError) as exc:
        await update(md_ctx, "TEST-2")
    assert exc.value.code == "audit_unavailable"
    assert await current_address(md_ctx) == OLD and await history_count(md_ctx) == 0

async def test_replay_changes_once(md_ctx):
    first, second = await update(md_ctx, "TEST-3"), await update(md_ctx, "TEST-3")
    assert second.status == "already_changed" and second.change_id == first.change_id
    assert await history_count(md_ctx) == 1

async def test_value_changed_since_preview_is_not_overwritten(md_ctx):
    await update(md_ctx, "TEST-4")
    with pytest.raises(ToolError) as exc:
        await update(md_ctx, "TEST-5")  # still expects OLD
    assert exc.value.code == "stale_value" and await history_count(md_ctx) == 1
```

- [ ] **Step 3: Tests schlagen fehl**
  Run: `.venv/bin/python -m pytest -q tests/unit/test_master_data.py`
  Expected: FAIL (ImportError)

- [ ] **Step 4: Domain, Modelle und Repository umsetzen**, dazu Migration `0004` (`down_revision = "0003"`).

- [ ] **Step 5: Tools umsetzen und registrieren.**
  - `update_master_data` lädt in `write` mit `current(..., lock=True)`, prüft dann `expected` (`stale_value`) und danach erneut `check_change` (nicht `valid` → `invalid_change`).
  - Payloads: `current.loaded` `{}`, `validation.completed` `{"field", "status", "code"}`, `change.requested` `{"field"}`, `changed` wie im Test mit sortierten `changed_parts`.
  - Klassifikation: `master_data.changed` ist `personal`, die übrigen sind `internal`.

- [ ] **Step 6: Event-Texte ergänzen.** `SAFE_FIELDS` bekommt `change_id` und `field`. Texte: „Aktuelle Stammdaten geladen“, „Stammdaten geprüft: {field} ({status})“, „Stammdatenänderung beauftragt: {field}“, „Stammdaten geändert: {field} · Vorgang {change_id}“. `VALUE_LABELS["field"]`: Adresse, Geschlechtseintrag, Versicherungsstatus.

- [ ] **Step 7: Testhelfer korrigieren:** `cp_id_for_async` berücksichtigt nur Adressen mit `valid_to IS NULL`.

- [ ] **Step 8: Prüfen**
  Run: `.venv/bin/python -m pytest -q && make up && .venv/bin/python -m pytest -q -m integration tests/integration/test_master_data_tx.py tests/integration/test_callback_tx.py`
  Expected: alle PASS

- [ ] **Step 9: Commit:** `git add packages infra tests && git commit -m "feat(master-data): validated changes with history and atomic outbox events"`

### Task 4: Stammdaten im Chat ändern

**Files:**
- Create: `packages/agent_graphs/subgraphs/master_data_change.py`
- Modify: `packages/domain/enums.py` (`Intent`), `packages/agent_graphs/{main_graph,state,prompts,confirmation}.py`, `packages/agent_graphs/nodes/route_intent.py`, `packages/agent_graphs/subgraphs/care_guidance.py` (`flow_text`), `packages/event_contracts/{topics,summaries}.py`, `apps/orchestrator_api/service.py` (`STEP_LABELS`), `apps/streamlit_ui/views/{confirmation,tool_results,help}.py`, `locales/de.json`, `tests/model_evaluation/cases.yaml`
- Test: `tests/graph/test_master_data_change.py`, `tests/graph/test_coverage_matrix.py`, `tests/unit/{test_help_view,test_streamlit_app}.py`

**Interfaces:**
- Consumes: Domain und Tools aus Task 3.
- Produces:
  - `Intent.MASTER_DATA_CHANGE`, in `USE_CASE_INTENTS` enthalten. Event `intent.master_data_change.detected`, Text „Anliegen erkannt: Stammdaten ändern“.
  - `MasterDataExtraction(BaseModel)`: `field: MasterDataField | None`, `street`, `postal_code`, `city`, `value` (je `str | None`), `for_other_person: bool = False`, `cancel: bool = False`.
  - `build_master_data_subgraph()` mit dem Knoten `master_data_collect` (`guard_node`), im Hauptgraph als `master_data_change`.
  - State: `master_data: dict` (`{"field", "proposed"}` oder leer) und `private_message_ids: list[str]`. Beide bleiben über Nachrichten hinweg erhalten.
  - `pending.data = {"comparison": comparison_rows(...), "effect": t("master_data.effect.<field>")}`

- [ ] **Step 1: Failing Graph-Tests schreiben.** Der Helfer `say(env, text, **extraction)` skriptet `RouteDecision(MASTER_DATA_CHANGE, 0.9)` und `MasterDataExtraction(**extraction)` für `PRIVATE_DATA` und ruft danach `env.run(text)` als P001 auf. `current(env)` liest die Adresse aus der Datenbank. `OLD` und `NEW` sind wie in Task 3.

```python
MOVE = "Ich bin umgezogen: Rosenweg 8, 04109 Leipzig."

async def test_comparison_then_confirmed_change(graph_env):
    out = await say(graph_env, MOVE, field="address", **NEW)
    assert out["pending"]["tool_name"] == "update_master_data"
    assert out["pending"]["data"]["comparison"][0]["Neu"] == "Rosenweg 8"
    assert await current(graph_env) == OLD  # nothing changes before the confirmation
    out = await graph_env.resume(out["pending"]["confirmation_id"], "approve")
    assert await current(graph_env) == NEW
    assert out["answer"] == t("master_data.changed", field="Adresse")
    expected = ["customer.message.received", "intent.master_data_change.detected",
                "master_data.current.loaded", "master_data.validation.completed",
                "action.confirmation.requested", "action.confirmation.granted",
                "master_data.change.requested", "master_data.changed",
                "assistant.response.sent"]
    assert [x for x in graph_env.event_types() if x in expected] == expected
    assert graph_env.causation_is_linear()
    assert len({e.correlation_id for e in graph_env.events()}) == 1

async def test_no_address_in_any_event(graph_env):
    out = await say(graph_env, MOVE, field="address", **NEW)
    await graph_env.resume(out["pending"]["confirmation_id"], "approve")
    # only text fields: random ids and timestamps could contain the digits of a postal code
    dump = "".join(f"{e.payload}{e.summary}" for e in graph_env.events())
    assert not any(v in dump for v in [*OLD.values(), *NEW.values()])

async def test_other_persons_move_never_changes_own_address(graph_env):
    out = await say(graph_env, "Meine Mutter ist umgezogen: Rosenweg 8, 04109 Leipzig.",
                    field="address", for_other_person=True, **NEW)
    assert out["pending"] is None and out["answer"] == t("master_data.other_person")
    assert await current(graph_env) == OLD

async def test_missing_part_is_named_and_completed(graph_env):
    out = await say(graph_env, "Ich wohne jetzt im Rosenweg 8 in Leipzig.", field="address",
                    street="Rosenweg 8", city="Leipzig")
    assert "Postleitzahl" in out["answer"] and out["awaiting_input"]
    out = await say(graph_env, "04109", postal_code="04109")
    assert out["pending"]["args"]["proposed"] == NEW

async def test_rejected_draft_is_not_reused(graph_env):
    out = await say(graph_env, MOVE, field="address", **NEW)
    await graph_env.resume(out["pending"]["confirmation_id"], "reject")
    assert await current(graph_env) == OLD
    out = await say(graph_env, "Meine neue Straße ist der Birkenweg 3.", field="address",
                    street="Birkenweg 3")
    assert out["pending"] is None and "Postleitzahl" in out["answer"]

async def test_status_change_explains_next_step(graph_env):
    out = await say(graph_env, "Ich bin jetzt familienversichert.", field="insurance_status",
                    value="familienversichert")
    assert out["pending"] is None and out["answer"] == t("master_data.code.proof_required")

async def test_address_message_never_reaches_cloud_models(graph_env):
    await say(graph_env, MOVE, field="address", **NEW)
    script_care_rag(graph_env)
    graph_env.deps.store = FakeKnowledgeStore()
    graph_env.route_to(Intent.CARE_GUIDANCE)
    await graph_env.run("Was ist Pflegeberatung?")
    sent = graph_env.messages_sent_to(ModelRole.CLOUD_STANDARD, ModelRole.CLOUD_REASONING)
    assert sent and not any(v in str(m.content) for m in sent for v in NEW.values())
```

  Dazu kommen drei Tests mit ihrem Auslöser:
  - `test_invalid_tool_arguments_give_fixed_text`: Validierungstool durch einen Fehler `invalid_arguments` ersetzt → `errors.tool_failed`, kein `pending`.
  - `test_tool_timeout_gives_fixed_text`: `get_insured_profile` läuft in ein Timeout → `errors.tool_failed`, Adresse bleibt `OLD`.
  - `test_crisis_mid_change_short_circuits`: nach einer Rückfrage folgt „Ich will nicht mehr leben.“ → `crisis.text`, kein `pending`.

- [ ] **Step 2: Tests schlagen fehl**
  Run: `.venv/bin/python -m pytest -q tests/graph/test_master_data_change.py`
  Expected: FAIL (`Intent` hat kein `MASTER_DATA_CHANGE`)

- [ ] **Step 3: `master_data_collect` umsetzen.** Der Ablauf ist fest, das Modell ruft keine Tools auf:
  1. ID der letzten `HumanMessage` zu `private_message_ids` hinzufügen. Auch jeder Fehlerausgang gibt diese Liste zurück, deshalb `GatewayError` im Knoten abfangen.
  2. Mit `PRIVATE_DATA` nur die letzte Nachricht (`wrap_user`) und den offenen Entwurf auswerten, nicht den Verlauf. Ein neues Feld verwirft den alten Entwurf, sonst ergänzen nicht leere Werte ihn.
  3. `for_other_person` → `master_data.other_person`, `cancel` → `confirm.rejected`. Beides leert den Entwurf und beendet den Ablauf.
  4. `get_insured_profile` ausführen. Ohne `field` mit `master_data.ask_field` nachfragen; die aktuellen Werte stehen in den Tool-Ergebnissen.
  5. `validate_master_data_change` ausführen. Ein Tool-Fehler führt zu `errors.tool_failed`.
     - `incomplete`: fehlende Angaben auf Deutsch nennen, Entwurf behalten, `awaiting_input=True`.
     - `invalid`, `unchanged` und `not_allowed`: Text aus `master_data.code.*`, Entwurf leeren, `awaiting_input=False`.
     - `valid`: `pending_for(turn, "update_master_data", {"field", "proposed": check.after, "expected": check.before})`, dann `summary=t("master_data.confirm", field=…)` und `data` setzen. Entwurf sofort leeren, `awaiting_input=False`.
  6. Jeder Ausgang setzt `active_use_case`.

- [ ] **Step 4: Einbinden.**
  - Hauptgraph und `STEP_LABELS` ergänzen. Ein Wechsel des Anliegens leert auch `master_data`.
  - `flow_text` überspringt alle Nachrichten aus `private_message_ids`, **bevor** die letzten sechs ausgewählt werden.
  - `ROUTE_PROMPT`: neues Anliegen „eigene Stammdaten ansehen oder ändern (Adresse, Geschlechtseintrag, Versicherungsstatus)“; aus `later_phase` streichen.
  - `SAFETY_PROMPT`: `other_person_data` gilt auch beim Ändern fremder Daten. Beispiel false: „Ich bin umgezogen, meine neue Adresse ist …“. Beispiel true: „Ändere die Adresse meines Nachbarn.“
  - Neuer `MASTER_DATA_EXTRACT`-Prompt (mit `with_rules`): nur ausdrücklich genannte Werte, höchstens **eine** Änderung, `for_other_person=true`, sobald es nicht um die Daten der schreibenden Person geht.

- [ ] **Step 5: Datenleck schließen:** In `prepare_confirmation` das Feld `summary` aus dem Payload von `action.confirmation.requested` entfernen. Die Person sieht den Text weiterhin im Chat.

- [ ] **Step 6: Texte und UI ergänzen.**
  - `master_data.*` in `de.json`: `confirm` („{field} ändern“), `changed` („Ihre Änderung ist gespeichert: {field}. Möchten Sie noch etwas ändern?“), `stale` („Ihre Daten wurden inzwischen geändert. Ich habe nichts überschrieben. Bitte starten Sie die Änderung noch einmal.“), `other_person` („Ich kann nur Ihre eigenen Stammdaten ändern. Ich habe nichts geändert.“), `ask_field`, `ask_missing`, `missing.*`, `effect.*` sowie `code.*` für alle Codes aus Task 3 und `unchanged`. `code.proof_required`: „Ihren Versicherungsstatus kann ich nicht im Chat ändern. Dafür braucht Ihre Kasse einen Nachweis. Bitte wenden Sie sich an den Kundenservice. Ich habe nichts geändert.“
  - `result_text` ordnet `update_master_data` und `stale_value` diesen Texten zu. „Stammdaten ändern“ aus `fallback.later_phase` und `help.later.items` streichen.
  - Die Bestätigung zeigt `comparison` als `st.table` und `effect` als Text, nicht mehr im JSON. Test: `test_confirmation_shows_before_and_after` in `test_streamlit_app.py` findet „Lindenstraße 4“ und „Rosenweg 8“ in `at.table`.
  - Labels der drei Tools und einen Hilfe-Eintrag mit drei Beispielen ergänzen; `test_help_view.py` anpassen. In `cases.yaml` bekommt ein vorhandener Fall zur Stammdatenänderung das neue Anliegen, sonst einen neuen Fall „Ich bin umgezogen.“ mit `{intent: master_data_change, tool: null}`.

- [ ] **Step 7: Abdeckung eintragen:** `COVERAGE["master_data_change"]` verweist für alle acht Fälle auf die Tests aus Step 1.

- [ ] **Step 8: Prüfen**
  Run: `.venv/bin/python -m pytest -q`
  Expected: alle PASS

- [ ] **Step 9: Commit:** `git add packages apps locales tests && git commit -m "feat(chat): change master data with before/after preview and confirmation"`

### Task 5: Datenänderung und Event-Spur im Service-Cockpit

**Files:**
- Create: `infra/migrations/versions/0005_service_event_trail.py`
- Modify: `packages/data_access/{models,service_repository,__init__}.py`, `apps/service_cockpit/{app,data}.py`
- Test: `tests/unit/{test_service_inbox_mapping,test_service_cockpit}.py`, `tests/integration/test_service_repository.py`

**Interfaces:**
- Consumes: `MasterDataHistory`, `comparison_rows` (Task 3), `OutboxRepository.pending_count` (Task 1).
- Produces:
  - `ServiceEventLog.correlation_id` (Text, nullable, Index) und `.causation_id` (Text, nullable). `record` füllt beide, `LogItem` enthält beide mit Default `None`.
  - `inbox_kind(master_data.changed)` → `("master_data", payload["change_id"])`.
  - `MasterDataDetails(name: str, field: MasterDataField, before: dict[str, str], after: dict[str, str], changed_at: datetime)`
  - `ServiceRepository.master_data_details(change_id: str) -> MasterDataDetails | None` und `.trail(event_id: str) -> list[ServiceEventLog]`. `trail` liefert alle Events mit der `correlation_id` dieses Events, sortiert nach `occurred_at`; leer bei unbekanntem Event oder fehlender `correlation_id`. Beide Methoden gibt es auch in `CockpitData`.
  - `CockpitStats` bekommt `master_data: int = 0` und `outbox_pending: int = 0`.

- [ ] **Step 1: Failing tests schreiben.** `FakeData` um `changes` und `trails` erweitern. `CHANGE` ist ein Inbox-Eintrag `e9` mit `kind="master_data"` und `ref_id="MD-1"`. `TRAIL` enthält drei `LogItem`s: `customer.message.received`, `action.confirmation.granted`, `master_data.changed`.

```python
# tests/unit/test_service_inbox_mapping.py
def test_master_data_change_maps_to_history_entry():
    event = ev("master_data.changed", {"change_id": "MD-1", "field": "address"})
    assert inbox_kind(event) == ("master_data", "MD-1")

# tests/unit/test_service_cockpit.py – run(...) patches get_data like the existing tests
def test_change_card_shows_before_after_and_trail(monkeypatch):
    at = run(monkeypatch, FakeData([CHANGE], changes={"MD-1": DETAILS_MD}, trails={"e9": TRAIL}))
    assert not at.exception and "Lindenstraße 4" in str(at.table[0].value)
    text = " ".join(m.value for m in at.markdown)
    assert "Max Beispiel" in text and "customer.message.received" in text

def test_change_without_history_shows_loading(monkeypatch):
    at = run(monkeypatch, FakeData([CHANGE]))
    assert not at.exception
    assert any("Details werden geladen" in m.value for m in at.markdown)

def test_tech_box_shows_waiting_outbox_events(monkeypatch):
    at = run(monkeypatch, FakeData(outbox_pending=7))
    assert any("Outbox: 7 Ereignisse warten" in m.value for m in at.markdown)
```

  Integration: `test_trail_contains_only_own_correlation` speichert drei Events in falscher Reihenfolge, eines davon mit fremder `correlation_id`. `trail` liefert genau die zwei passenden in zeitlicher Reihenfolge.

- [ ] **Step 2: Tests schlagen fehl**
  Run: `.venv/bin/python -m pytest -q tests/unit/test_service_inbox_mapping.py tests/unit/test_service_cockpit.py`
  Expected: FAIL

- [ ] **Step 3: Umsetzen,** Migration `0005` (`down_revision = "0004"`).
  - Der Abschnitt **Stammdatenänderungen** steht ganz oben, die vierte Kennzahl davor.
  - Jede Karte (`key="change-<event_id>"`) zeigt Name, `comparison_rows` als `st.table` und „Erledigt“. Darunter folgt der Expander „Spur in Kafka“ mit Uhrzeit, Topic, `event_type` und Klartext je Event. Fehlende Historie zeigt „Details werden geladen …“.
  - Die Technik-Box zeigt „Outbox: N Ereignisse warten“.
  - Personendaten werden nur über die `change_id` aus dem Event nachgeschlagen. Docstrings entsprechend ergänzen.

- [ ] **Step 4: Prüfen**
  Run: `.venv/bin/python -m pytest -q && make up && .venv/bin/python -m pytest -q -m integration tests/integration/test_service_repository.py tests/integration/test_service_cockpit_happy_path.py`
  Expected: alle PASS

- [ ] **Step 5: Commit:** `git add packages apps infra tests && git commit -m "feat(cockpit): master data changes with before/after and Kafka trail"`

### Task 6: Kafka-Ausfall und Demo-Weg absichern

**Files:**
- Create: `tests/integration/test_outbox_delivery.py`, `tests/end_to_end/test_master_data_e2e.py`
- Modify: `Makefile`, `tests/support/kafka.py`, `tests/end_to_end/test_global_rules.py`, `tests/integration/{test_kafka_chain,test_reset_demo}.py`

**Interfaces:**
- Consumes: `OutboxEventPublisher`, `DemoCheckContext`, `ServiceRepository.trail` und die Helfer `chat`, `confirm`, `new_session`.
- Produces:
  - `kafka_paused()` als Context-Manager in `tests/support/kafka.py`: `docker compose … pause kafka`, im `finally` **immer** `unpause`. `test_global_rules.py` nutzt ihn ebenfalls.
  - Make-Ziele:
    - `kafka-pause` und `kafka-resume`: `$(COMPOSE) pause kafka` bzw. `unpause kafka`
    - `kafka-lag`: `$(COMPOSE) exec kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group service-cockpit`
    - `kafka-replay`: `kafka-console-consumer.sh` im Container mit Topic `domain-events`, `--from-beginning`, `--group replay-demo-$$(date +%s)`, `--timeout-ms 8000` und Ausgabe von Schlüssel und Headern. Der erwartete Timeout am Ende gilt nicht als Fehler.
    - `demo-check`: zusätzlich `test_outbox_delivery.py` und `test_master_data_tx.py`

- [ ] **Step 1: Ausfalltests ohne Modell schreiben** (gegen den laufenden `outbox-worker`):
  - `test_worker_delivers_outbox_event`: Ein Event ist nach höchstens 15 s mit `published_at` markiert und liegt in Kafka.
  - `test_kafka_outage_loses_nothing_and_keeps_order`: In `kafka_paused()` müssen drei `publish`-Aufrufe zusammen unter 2 s dauern. Nach weiteren 3 s sind alle drei noch offen. Nach dem Fortsetzen liegen sie binnen 60 s in Kafka. Nach Entfernen doppelter `event_id`s bleibt die Reihenfolge gleich.

- [ ] **Step 2: E2E-Tests schreiben und anpassen** (brauchen den OpenRouter-Key; ohne Key überspringen und so melden):
  - Neu: `test_address_change_survives_kafka_outage`. P001 schreibt in `kafka_paused()` die Nachricht aus Abschnitt 2 des Demo-Skripts und bestätigt. Die Antwort lautet `master_data.changed`. Nach dem Fortsetzen erscheint binnen 60 s ein Cockpit-Eintrag dieses Gesprächs. Dessen `trail` beginnt mit `customer.message.received` und enthält `master_data.changed`. Am Ende setzt der Test Max' Adresse in der Datenbank zurück und löscht die neue Historie.
  - `test_care_callback_refused_while_kafka_is_down` wird zu `test_care_callback_survives_kafka_outage`: Der Rückruf gelingt, `callback.requested` erreicht Kafka binnen 60 s.
  - `test_kafka_chain.py`: Wegen der asynchronen Zustellung bis `assistant.response.sent` der Bestätigung lesen (höchstens 30 s) und Duplikate über `event_id` entfernen.

- [ ] **Step 3: Reset-Test erweitern:** `audit_outbox` und `master_data_history` stehen in `report.tables_truncated`.

- [ ] **Step 4: Make-Ziele ergänzen und alles prüfen**
  Run: `make up && make demo-check && .venv/bin/python -m pytest -q -m e2e tests/end_to_end/test_master_data_e2e.py tests/end_to_end/test_service_cockpit_e2e.py tests/end_to_end/test_global_rules.py && .venv/bin/python -m pytest -q -m integration && make reset-demo && make kafka-lag`
  Expected: alle PASS. Danach sind Outbox und Lag 0, und `outbox-worker`, `service-worker` und `kafka` laufen.

- [ ] **Step 5: Commit:** `git add Makefile tests && git commit -m "test(kafka): prove outage, catch-up and master data demo path"`

### Task 7: Demo-Skript und Kafka-Doku für Kollegen

**Files:**
- Modify: `docs/demo_script.md` (neu aufbauen), `docs/kafka/README.md` (Leitfaden), `docs/kafka/demo_kafka.md` (nur noch kurzer Verweis auf `../demo_script.md`), `docs/{architecture,testing}.md`, `README.md`

**Interfaces:**
- Consumes: Make-Ziele, UI-Texte und Event-Namen aus Task 1–6. Maßgeblich ist der Code.

- [ ] **Step 1: `docs/demo_script.md` schreiben.** Das ist das einzige Vortragsskript. Regieanweisungen sind englisch wie bisher, Eingaben und **gesprochene Sätze** deutsch. Jeder Abschnitt enthält *Do*, *Point at*, *Say* und *If it fails*. Kernaussage am Anfang: **„Die Datenbank kennt den aktuellen Stand. Kafka erzählt allen Diensten, was passiert ist.“**

| # | Abschnitt (Minuten) | Inhalt |
|---|---|---|
| 0 | Vorbereitung | `make up`, `make demo-check`, `make reset-demo`. Tabs: 8501, 8502, 8080, Terminal. Outbox und Lag müssen 0 sein. Einen Durchlauf als Screenshots sichern. |
| 1 | Das Problem (1) | Mehrere Abteilungen müssen von einem Umzug erfahren. Direkte Aufrufe koppeln alle Systeme aneinander. |
| 2 | **Datenänderung (3)** | **Max Beispiel** wählen: `Ich bin umgezogen. Meine neue Adresse ist Rosenweg 8, 04109 Leipzig.` Vorher/Nachher zeigen, **vor** dem Klick: „Noch ist nichts geändert.“ Dann **Bestätigen**. |
| 3 | Reaktion im Cockpit (2) | Die Karte erscheint, „Spur in Kafka“ öffnen: von der Nachricht bis `master_data.changed`. „Der Chat kennt das Cockpit nicht.“ |
| 4 | Event in Kafbat (2) | `master_data.changed` in `domain-events` öffnen: Schlüssel, Offset, Header, Klartext, `correlation_id`, `causation_id`, `change_id`. Es steht **keine Adresse** darin. |
| 5 | Leser fällt aus (2) | `make worker-stop`, im Chat `Welche Stammdaten sind gespeichert?`, dann `make kafka-lag` (> 0), `make worker-start`, Lag wieder 0. „Kafka merkt sich, wie weit jeder Leser ist.“ |
| 6 | **Kafka fällt aus (3)** | `make kafka-pause`. Im Chat `Meine Adresse ist jetzt Rosenweg 10, 04109 Leipzig.` und **Bestätigen**. Der Chat meldet Erfolg, im Cockpit steigt „Outbox: N Ereignisse warten“, es kommt keine neue Karte. **Nicht zu Kafbat wechseln**, es hängt jetzt. `make kafka-resume`: Outbox geht auf 0, die Karte erscheint. |
| 7 | Neuer Leser (1) | `make kafka-replay`: Eine neue Gruppe liest alte Events, ohne Chat oder Cockpit zu ändern. |
| 8 | Nutzen für uns (2) | Tabelle aus dem Leitfaden und die Frage: „Welche Ereignisse in euren Systemen interessieren mehr als einen Dienst?“ |

  Dazu kommen:
  - eine **Kurzfassung (ca. 8 Minuten)** mit den Abschnitten 1, 2, 3, 6 und 8
  - eine Tabelle mit Pannen: Modell langsam oder aus, Rückfrage im Chat, hängendes Kafbat, Worker startet nach dem Ausfall verzögert neu (`make worker-start`), Kafka noch pausiert (**immer zuerst `make kafka-resume`**)
  - wahrscheinliche Fragen mit kurzer Antwort: Warum nicht nur eine Datenbanktabelle? Gibt es Duplikate? Ist das „exactly once“? Was ist mit Datenschutz und Löschung? Wie lange bleiben Events erhalten? Wie skaliert das mit mehr Partitionen? Wann lieber kein Kafka?
  - als Anhang die bisherigen Demos (Leistungen, Bescheid, Pflege, Sicherheit, Export), damit keine Phase-1-Demo verloren geht

- [ ] **Step 2: `docs/kafka/README.md` zum Leitfaden ausbauen:**
  1. Kafka in fünf Begriffen: Event, Topic, Offset, Consumer-Group, Lag.
  2. Mermaid-Sequenz der Datenänderung: Chat → eine Transaktion (Stammdaten + Historie + Outbox) → `outbox-worker` → Kafka → `service-worker` → Cockpit.
  3. Tabelle **Muster | Problem | Code | Demo-Abschnitt**: Outbox, Idempotenz je Aktion (`idempotency_key`), Idempotenz je Event (`event_id`), Consumer-Group und Offset nach dem Datenbank-Commit, Kausalkette, Verweis statt Personendaten, Lesemodell, Replay.
  4. Das gekürzte JSON eines echten `master_data.changed` aus Kafbat.
  5. Ausfalltabelle für API, PostgreSQL, `outbox-worker`, Kafka, `service-worker` und Cockpit: Was läuft weiter, was wartet, was holt auf? Fällt PostgreSQL aus, kann auch die API nicht speichern.
  6. **So können wir Kafka nutzen.** Heute umgesetzt: Service-Cockpit, Audit-Spur. Als **Idee** gekennzeichnet: Versand einer neuen Gesundheitskarte, CRM-Abgleich, Betrugserkennung, Kennzahlen. Je Idee Event, Leser und Nutzen nennen.
  7. **Checkliste für ein neues Event:** fachliche Tatsache in der Vergangenheitsform, Topic, Schlüssel, keine Personendaten, Klartext, Outbox, idempotenter Leser, Test. Dazu die kürzeste Anleitung für einen neuen Leser: eigene `group_id`, Duplikate erkennen, Offset erst nach der Verarbeitung committen.
  8. Wann Kafka **nicht** passt und was im Prototyp fehlt: ein Broker, eine Partition, keine Verschlüsselung oder Zugriffsrechte, keine Schema-Registry, ungenutztes Dead-Letter-Topic, keine Aufbewahrungsregeln. Ein Event, das Kafka dauerhaft ablehnt, hält alle folgenden in der Outbox auf. Auch Pseudonyme wie die Personen-ID sind schützenswert.
  9. Links auf Folien, PDF (tatsächlicher Dateiname `Kafka im KK-Assistenten.pdf`), Demo-Skript, Spec und diesen Plan.

- [ ] **Step 3: Übrige Doku angleichen.**
  - README und `architecture.md`: Use Case 7, neue Tools, Policy, Tabellen, Events, `outbox-worker`, Readiness ohne Kafka, Make-Ziele und Entscheidungen 1–6. Phase 2 steht bis Task 10 auf „teilweise umgesetzt (Profilgedächtnis offen)“.
  - `testing.md`: `demo-check` pausiert Kafka kurz und darf nicht während einer Vorführung laufen.
  - Veraltete Aussagen suchen: `grep -rniE --include='*.md' "before the( database)? commit|publish before|Kafka is (down|unavailable)|no transactional outbox|erst Kafka|kafka_vortrag" README.md docs/*.md docs/kafka`. Erwartet sind keine Treffer, die das alte Verhalten noch als aktuell beschreiben.

- [ ] **Step 4: Doku gegen das System prüfen:** Jede Eingabe, jeden Befehl, Button und jedes Event aus Abschnitt 0–7 einmal ausführen. Abweichungen im Skript korrigieren und alle relativen Links prüfen.

- [ ] **Step 5: Commit:** `git add README.md docs/demo_script.md docs/architecture.md docs/testing.md docs/kafka && git commit -m "docs(kafka): talk script and guide based on the master data change"`

### Task 8: Folien, Generalprobe und Freeze

**Files:**
- Modify: Slides-Artefakt `https://claude.ai/artifact/4LskURvzXATJumjwAwh9rE`, `docs/kafka/Kafka im KK-Assistenten.pdf` (Export durch die Person), bei Abweichungen `docs/demo_script.md`

- [ ] **Step 1: Artefakt lesen und die Änderungen zur Freigabe vorlegen.** Erst nach dem OK veröffentlichen:

| Folie | Änderung |
|---|---|
| 5 | Outbox und `outbox-worker` zwischen Chat-App und Kafka ergänzen |
| 6 | `domain-events`: „Stammdaten geändert“, im Cockpit „Vorher/Nachher“ |
| 7 | Beispiel `master_data.changed` mit `change_id`, ohne Adresse |
| 8 | **Jetzt falsch:** „Erst Kafka, dann Datenbank“ wird zu „Eine Transaktion: Änderung + Outbox“. Text: „Fällt Kafka aus, wartet das Ereignis sicher in der Datenbank.“ |
| 9 | Stammdatenänderungen und „Spur in Kafka“ ergänzen |
| 10 | Beide Ausfälle zeigen: Leser aus → Lag, Kafka aus → Outbox. Messwerte nur aus der Generalprobe, mit deren Datum |
| 11 | „Was noch fehlt“ an Punkt 8 des Leitfadens angleichen |
| 12 | Demo: Adressänderung → Outbox → Kafka → Cockpit |
| Neu, vor 11 | „So können wir Kafka nutzen“: Heute und Ideen klar getrennt, mit der Diskussionsfrage |

- [ ] **Step 2: PDF erneuern:** Die Person exportiert das PDF und ersetzt die vorhandene Datei. Danach die Seiten lesen und Folie 8 prüfen. Solange das alte PDF dort liegt, gilt dieser Schritt als offen.

- [ ] **Step 3: Zwei Generalproben.** Nach `make demo-check` und `make reset-demo` einmal die lange und nach einem weiteren `make reset-demo` einmal die kurze Fassung mit Stoppuhr durchspielen. Bestanden heißt:
  - Beide Adressänderungen erscheinen im Cockpit, jeweils mit vollständiger Spur.
  - Lag und Outbox stehen nach den Ausfällen binnen 60 s wieder auf 0.
  - Kein Event enthält in `payload` oder `summary` `Rosenweg`, `Lindenstraße`, `04109` oder `10115`. Das mit `read_events` aus `tests/support/kafka.py` über alle sechs Topics prüfen, nicht nur in Kafbat. IDs und Zeitstempel zählen nicht mit, weil sie zufällig passende Ziffern enthalten können.
  - Die lange Fassung dauert höchstens 17 Minuten, die kurze höchstens 9.

  Gemessene Zeiten im Skript eintragen und Screenshots für den Notfall sichern (nicht committen).

- [ ] **Step 4: Freeze:** Alle Standardtests und Ruff laufen lassen, Doku und PDF committen (`git commit -m "docs(kafka): final slides and rehearsed demo"`), zuletzt `make reset-demo`. Bis nach dem Vortrag nichts mehr ändern. Push, Pull Request oder Merge nur auf ausdrücklichen Wunsch.

---

## Block B – nach dem Vortrag

### Task 9: Profilfakten mit Einwilligung speichern

**Files:**
- Create: `packages/domain/profile_facts.py`, `packages/data_access/profile_fact_repository.py`, `packages/tool_contracts/profile_facts.py`, `packages/agent_graphs/tools/profile_facts.py`, `infra/migrations/versions/0006_profile_facts.py`
- Modify: `packages/data_access/{models,__init__}.py`, `packages/domain/enums.py`, `packages/model_gateway/policy.py`, `packages/agent_graphs/tools/__init__.py`, `packages/event_contracts/{topics,summaries}.py`
- Test: `tests/unit/test_profile_facts.py`, `tests/integration/test_profile_facts_tx.py`

**Interfaces:**
- Consumes: `confirmed_write`, `WriteEvent`.
- Produces:
  - `FactCandidate(key: Literal["mobility", "preferred_contact_time"], value: str)`. Werte für `mobility`: `car`, `no_car`; für `preferred_contact_time`: `morning`, `afternoon`.
  - `detect_fact(text: str) -> FactCandidate | None`: feste Regeln ohne Modell, nur für Aussagen in der Ich-Form. Widersprüchliche Aussagen ergeben `None`.
  - Tabellen `profile_fact` (`id` `PF-<10 hex>` PK, `person_id` FK, `key`, `value`, `valid_from`, `valid_to` nullable, beide timestamptz, `idempotency_key` unique) und `profile_fact_consent` (`id` `PC-<10 hex>` PK, `fact_id` FK unique, `confirmation_reference`, `granted_at` timestamptz). Ein partieller Unique-Index auf `(person_id, key)` für `valid_to IS NULL` lässt nur einen aktuellen Wert zu (Postgres und SQLite).
  - `ProfileFactRepository(session)`: `current(person_id, key, *, lock=False) -> str | None` (ohne gespeicherten Fakt kommt `mobility` aus `has_car`; `lock` sperrt die Personenzeile), `save(person_id, candidate, now: datetime, key) -> ProfileFact`, `find_by_key(person_id, key) -> ProfileFact | None`. `save` beendet den alten Wert und legt Fakt und Einwilligung an.
  - Tools: `propose_profile_fact(key, value)` → `{"status": "known" | "new" | "changed", "current": str | None}`; `save_confirmed_profile_fact(key, value, expected)` → `{"fact_id", "status": "saved" | "already_saved"}` mit `stale_value` wie in Task 3.
  - `UseCase.PROFILE_MEMORY = "profile_memory"`. Policy: keine Modellrollen, beide Tools erlaubt, keine `cloud_fields`, Speichern nur mit Bestätigung, 30 s.
  - Event `profile.fact.saved` (Topic `domain-events`, Klassifikation `personal`), Payload nur `{"fact_id", "key", "consent_id"}`. Text: „Profilangabe mit Einwilligung gespeichert ({fact_id})“; `fact_id` kommt in `SAFE_FIELDS`.

- [ ] **Step 1: Failing tests schreiben**

```python
@pytest.mark.parametrize(("text", "expected"), [
    ("Ich habe kein Auto.", ("mobility", "no_car")),
    ("Ich nutze kein Auto.", ("mobility", "no_car")),
    ("Merken Sie sich bitte, dass ich kein Auto habe.", ("mobility", "no_car")),
    ("Ich habe ein Auto.", ("mobility", "car")),
    ("Ich bin nachmittags erreichbar.", ("preferred_contact_time", "afternoon")),
    ("Meine Mutter hat kein Auto.", None),
    ("Ich weiß nicht, ob meine Mutter ein Auto hat.", None),
    ("Ich bin vormittags und nachmittags erreichbar.", None),
])
def test_detects_only_clear_statements_about_oneself(text, expected):
    fact = detect_fact(text)
    assert (fact and (fact.key, fact.value)) == expected
```

  Integrationstests mit einer eigenen `TEST-`-Person, echtem `OutboxEventPublisher` und `DemoCheckContext`:
  - `test_fact_consent_and_event_are_saved_together`: je eine Zeile, `confirmation_reference` ist der Schlüssel, der Payload enthält keinen Profilwert.
  - `test_new_value_ends_old_value`: erst `no_car`, dann `car` ergibt zwei Zeilen; nur `car` hat `valid_to IS NULL`.
  - `test_outbox_failure_saves_nothing`: weder Fakt noch Einwilligung.
  - `test_replay_saves_once`: gleiche `fact_id`, Status `already_saved`, eine Zeile.
  - `test_stale_fact_is_not_overwritten`: veraltetes `expected` → `stale_value`, keine neue Zeile.

- [ ] **Step 2: Tests schlagen fehl:** `.venv/bin/python -m pytest -q tests/unit/test_profile_facts.py` → FAIL (ImportError)
- [ ] **Step 3: Umsetzen,** Migration `0006` (`down_revision = "0005"`). Beim Speichern liest `current(..., lock=True)` den Wert, bevor `expected` geprüft wird.
- [ ] **Step 4: Prüfen:** `.venv/bin/python -m pytest -q && make up && .venv/bin/python -m pytest -q -m integration tests/integration/test_profile_facts_tx.py` → alle PASS
- [ ] **Step 5: Commit:** `git add packages infra tests && git commit -m "feat(profile): consented profile facts with history and outbox event"`

### Task 10: Profilgedächtnis im Chat und Abnahme von Phase 2

**Files:**
- Create: `packages/agent_graphs/subgraphs/profile_memory.py`
- Modify: `packages/domain/enums.py` (`Intent`), `packages/agent_graphs/{main_graph,state,prompts,confirmation}.py`, `packages/agent_graphs/nodes/route_intent.py`, `packages/agent_graphs/subgraphs/care_guidance.py`, `packages/event_contracts/{topics,summaries}.py`, `apps/orchestrator_api/service.py`, `apps/streamlit_ui/views/{help,tool_results}.py`, `locales/de.json`, `README.md`, `docs/architecture.md`
- Test: `tests/graph/{test_profile_memory,test_coverage_matrix}.py`, `tests/unit/test_help_view.py`, `tests/end_to_end/test_phase2_acceptance.py`

**Interfaces:**
- Consumes: `detect_fact` und die Tools aus Task 9.
- Produces: `Intent.PROFILE_MEMORY`, Event `intent.profile_memory.detected` („Anliegen erkannt: Angabe merken“), State `fact_candidate: dict | None`, `build_profile_memory_subgraph()`.

- [ ] **Step 1: Failing Graph-Tests schreiben:**
  - `test_fact_is_saved_only_after_confirmation`: P001 (`has_car=True`) schreibt „Merken Sie sich bitte, dass ich kein Auto habe.“ → `pending` für `save_confirmed_profile_fact`, noch keine Zeile. Nach `approve` gibt es genau einen aktuellen Fakt `no_car`.
  - `test_rejected_fact_is_not_saved`: keine Zeile, und „Ja, bitte merken.“ bietet den Fakt nicht erneut an.
  - `test_known_fact_is_not_offered`: P005 (`has_car=False`) mit derselben Angabe → `profile.known`, kein `pending`.
  - `test_unclear_request_names_supported_facts`: „Merken Sie sich meine Lieblingsfarbe.“ → `profile.unsupported`.
  - `test_care_offers_new_fact_separately`: P001 nennt in der Pflegeberatung „Ich habe kein Auto.“ → Die Antwort enthält das Angebot, aber es gibt noch kein `pending` und keine Zeile. „Ja, bitte merken.“ (Anliegen `profile_memory`, Konfidenz 0,9) erzeugt ein `pending`. Der Pflegestand samt `callback_offered` bleibt erhalten, sodass „Ja, bitte Rückruf.“ danach noch funktioniert.
  - `test_invalid_fact_call_gives_fixed_text` und `test_fact_timeout_gives_fixed_text`: `errors.tool_failed`, nichts gespeichert.
  - `test_crisis_before_profile_memory`: Krisentext, kein `pending`.

- [ ] **Step 2: Tests schlagen fehl:** `.venv/bin/python -m pytest -q tests/graph/test_profile_memory.py` → FAIL (`Intent` hat kein `PROFILE_MEMORY`)

- [ ] **Step 3: Umsetzen.**
  - Der Teilgraph nutzt `detect_fact(last_user_text(state))`, sonst `fact_candidate`. Er ruft `propose_profile_fact` auf, leert `fact_candidate` und erstellt bei `new` oder `changed` ein `pending`. Kein Modell ist beteiligt.
  - Die Bestätigung nennt Angabe, Zweck („für spätere Termin- und Rückrufwünsche“) und bisherigen Wert. Bestätigung, Antworten und Events folgen Task 4.
  - `care_collect` merkt sich einen erkannten Fakt. Nach der Pflegeantwort prüft `care_offer` ihn mit `propose_profile_fact` und ergänzt nur bei `new` oder `changed` `profile.offer`: „Sie haben eine Angabe gemacht, die ich mir merken kann: {fact}. Schreiben Sie dafür „Ja, bitte merken“.“ Sonst wird der Kandidat verworfen. Das Rückrufangebot bleibt eigenständig.
  - Ein Wechsel **zu** `profile_memory` lässt `care`, `notice`, `master_data`, `active_use_case` und `awaiting_input` unverändert. Andere Wechsel löschen auch `fact_candidate`.
  - Routing-Prompt, Step-Labels, Texte, Tool-Labels, Hilfe samt Test und `COVERAGE["profile_memory"]` ergänzen. `clarification` verweist auf `test_unclear_request_names_supported_facts`.

- [ ] **Step 4: Abnahmetest schreiben (E2E):** `test_phase2_acceptance` ändert in `kafka_paused()` die Adresse von P001, speichert danach `no_car` und bestätigt beides. Nach dem Fortsetzen enthält Kafka binnen 60 s `master_data.changed` und `profile.fact.saved`. Beide Ketten führen zu `customer.message.received`. Jede `event_id` dieses Gesprächs aus `audit_outbox` kommt in Kafka an. Am Ende stellt der Test P001 wieder her.

- [ ] **Step 5: Prüfen**
  Run: `.venv/bin/python -m pytest -q && make up && make demo-check && .venv/bin/python -m pytest -q -m integration && .venv/bin/python -m pytest -q -m e2e tests/end_to_end/test_phase2_acceptance.py && .venv/bin/ruff check .`
  Expected: alle PASS. Ein übersprungener E2E-Test (fehlender Key) gilt nicht als Abnahme.

- [ ] **Step 6: Phase 2 abschließen:** Erst jetzt in README und `architecture.md` „Phase 2 umgesetzt“ eintragen. ChromaDB für Profilfakten bleibt als offener Punkt für Phase 3 stehen.

- [ ] **Step 7: Commit:** `git add packages apps locales tests README.md docs/architecture.md && git commit -m "feat(profile): confirmed profile memory completes phase 2"`

## Abdeckung der Spec

| Anforderung | Task |
|---|---|
| § 6.5 Outbox und Outbox-Worker | 1, 2, 6 |
| § 6.6 Idempotenz, protokollierte Wiederholung | 2, 3, 9 |
| Story 7: Regeln, Vergleich, Bestätigung, Atomarität, Fehlerfälle | 3, 4 |
| Story 7: Nachvollziehbarkeit (Werte über `change_id`, Entscheidung 2) | 3, 4, 5, 8 |
| § 5.4 und 5.5 Profilgedächtnis (ohne ChromaDB, Entscheidung 5), Story 6 Schritt 11 | 9, 10 |
| Abnahme: Adresse und Profilmerkmal, Kafka-Ausfall ohne Verlust | 6, 10 |
| Cockpit, Demo-Skript, Doku und Folien für Kollegen | 5, 7, 8 |
