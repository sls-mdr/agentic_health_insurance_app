# Terminbuchungsservice Hamburg – Implementierungsplan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Story 3 (Terminbuchung) läuft im Hauptrepo als neuer Use Case. Die Pflege-Beratung
speichert Profilfakten. Eine schlanke Streamlit-Hülle auf demselben Paket wird per
Export-Skript ins Prüfungsrepo kopiert.

**Architecture:**

- `packages/appointments` enthält die Fachlogik:
  - Modelle,
  - Ports,
  - eine SQLAlchemy-Implementierung für Postgres und SQLite,
  - Transitous- und OSRM-Clients,
  - Sprachwahl,
  - Seed,
  - Tool-Definitionen ohne LangChain.
- Das Hauptrepo erzeugt daraus `tool_contracts`-Specs und hängt einen Subgraph mit
  `run_tool_agent` und Outbox ein.
- `apps/appointment_lite` ist ein eigener kleiner LangGraph-Agent mit `interrupt()`, SQLite
  und Streamlit.
- `scripts/export_exam.py` kopiert Paket, Hülle, Tests und Doku ins Prüfungsrepo.

**Tech Stack:** Python 3.13, LangGraph 1.2, LangChain 1.4 / langchain-openai (OpenRouter),
SQLAlchemy 2.1 async (asyncpg/psycopg, aiosqlite), httpx, Pydantic 2, Streamlit, Alembic,
lingua-language-detector, langgraph-checkpoint-sqlite, LangSmith.

**Spec:** `docs/superpowers/specs/2026-12-18-terminbuchung-design.md`. Abschnitte 8 und 9
gehen den früheren Abschnitten vor.

## Global Constraints

- **Keine Hauptrepo-Imports im Paket.** `packages/appointments` importiert nur Standardbibliothek, `pydantic`, `sqlalchemy`, `httpx` und `lingua`. Nichts aus `agent_graphs`, `data_access`, `event_contracts`, `model_gateway`, `domain` oder `app_settings`.
- **Keine Personen-ID vom Modell.** Kein Tool nimmt eine Personen-ID vom Modell entgegen. Die Person kommt immer aus dem Laufzeitkontext.
- **Vier getrennte Bestätigungen.** Speicherung eines Fakts, externe Datenübertragung, Buchung, Stornierung. Ohne Bestätigung gibt es keine Schreibwirkung und keinen externen Aufruf.
- **Kein Schätzwert.** Fällt eine Fahrzeit-API aus, gibt es nie einen Schätzwert. Das Verkehrsmittel gilt dann als „nicht berechenbar“. Fallen alle aus, bricht der Schritt ab.
- **Koordinaten nach außen:** auf 3 Nachkommastellen gerundet. Keine Namen, keine Adresstexte. User-Agent `krankenkassen-prototyp/1.0 (training project)`. Timeout 10 s. Cache 1 h pro (Start, Ziel, Modus, Stunde). Höchstens 5 Praxen pro Anfrage.
- **Slots:** nächste 14 Tage ab `today`, Mo–Fr, 08:00–18:00 Uhr (letzter Beginn 17:30), Zeitzone `Europe/Berlin`, je Praxis und Tag 4–10 Slots, deterministisch.
- **Personen:**
  - P101: Eimsbüttel, Arbeit HafenCity, Stammdaten `has_car=True`, Auto verkauft.
  - P102: Wandsbek, Auto, frühere Kontakte Allgemeinmedizin und Orthopädie, Fakt `preferred_time_of_day=morning`.
  - P103: Altona, Arbeit Ottensen, kein Auto, Fakt `preferred_language=en`.
- **Praxen:** 20 erfundene Praxen an echten Hamburger Straßen. Allgemeinmedizin 10. Orthopädie, Dermatologie, HNO, Augenheilkunde und Gynäkologie je 2. Mindestens 2 Hausarztpraxen mit `en`.
- **Fakt-Schlüssel (Whitelist):** `has_car`, `preferred_mode`, `preferred_start`, `preferred_time_of_day`, `max_travel_minutes`, `preferred_language`, `needs_accessibility`, `preferred_contact_time`.
- **Vorrang beim Auto:** Ein gültiger Profilfakt geht den Stammdaten vor. Die Stammdaten ändert der Agent nie.
- **Antwortsprache**, in dieser Reihenfolge:
  1. Sprache der aktuellen Eingabe,
  2. letzte eindeutige Eingabe im Gespräch,
  3. Fakt `preferred_language`,
  4. `de`.
- **Ereignis-Payloads:** nur IDs und Codes, keine Adressen (Spec 6.4).
- **Sprachen der Texte:** Feste Texte kommen aus `de.json` / `en.json`. Systemprompts sind Englisch. Repo-Doku ist Englisch, außer `docs/demo_script.md`, das bleibt wie bisher Englisch mit deutschen Chat-Eingaben.
- **Alle Daten sind fiktiv.**

## Review Focus

Diese Fehlerfälle deckt kein Test der Spec direkt ab, sie treffen Nutzer aber am ehesten:

1. **Abgelaufener Slot.** Die Person bestätigt einen Slot, der inzwischen in der Vergangenheit liegt (gesucht 09:55, bestätigt 10:05 für 10:00). Erwartet: keine Buchung, `slot_past`, der Agent bietet die nächsten Slots an. Test in Task 3.
2. **Wunschzeitraum außerhalb der 14 Tage** („in drei Wochen“, „gestern“). Erwartet: Die Suche begrenzt das Fenster auf 14 Tage und sagt das (`window_clipped=true`), statt still nichts zu finden. Test in Task 6.
3. **Fachgebiet umgangssprachlich oder englisch** („Hautarzt“, „dermatologist“, „ENT“, „Frauenarzt“, „GP“). Erwartet: Das richtige Fachgebiet wird gefunden. Test in Task 6.
4. **Gemischte oder sehr kurze Eingabe** („Hi, ich brauche einen Termin“, „ok“, „10:30“). Erwartet: kein Sprachwechsel durch Zufall, sondern die Regel „letzte eindeutige Eingabe“. Test in Task 5.
5. **Personenwechsel im Dropdown mitten im Gespräch (Hülle).** Erwartet: neues Gespräch. Kein Zustand, keine offene Bestätigung und keine Fahrzeit-Zustimmung der vorigen Person wird übernommen. Test in Task 12.

---

## Dateiübersicht

```
packages/appointments/
  __init__.py            öffentliche Namen
  models.py              Pydantic-Modelle, Enums
  ports.py               Protocols: AppointmentStore, MemoryStore, TravelProvider, PersonDirectory
  tables.py              SQLAlchemy-Tabellen (eigene MetaData `appointments_metadata`)
  store_sql.py           SqlAppointmentStore, SqlMemoryStore, SqlPersonDirectory (nur Hülle)
  slots.py               deterministischer Slot-Generator
  geo.py                 Rundung, Luftlinie
  travel.py              TransitousClient, OsrmClient, CachedTravel, TravelPlanner
  language.py            detect_language, choose_language
  specialties.py         Fachgebiete + Synonyme DE/EN
  service.py             AppointmentService (Use-Case-Logik hinter den Tools)
  tools.py               TOOL_DEFS: Name, Beschreibung, Argumentmodell, Bestätigungsart
  prompts.py             Systemprompt-Bausteine (EN)
  texts.py               tt(key, lang, **params) über locales/
  locales/de.json, en.json
  seed_hamburg.py        PRACTICES, PERSONS, LOCATIONS, CONTACTS, FACTS, seed(session)
apps/appointment_lite/
  settings.py  llm.py  graph.py  costs.py  feedback.py  app.py  views/*.py
packages/observability/tracing.py   (Refactor: settings-freier Kern für den Export)
scripts/export_exam.py  scripts/llm_critique.py  scripts/eval_appointments.py
exam/  README.md  pyproject.toml  .env.example  manifest.yaml
Hauptrepo-Anbindung: infra/migrations/versions/0006_appointments_profile_facts.py,
  infra/seed/dataset.py, data_access/person_directory.py, tool_contracts/appointments.py,
  agent_graphs/tools/appointments.py, agent_graphs/subgraphs/appointment_booking.py,
  agent_graphs/subgraphs/care_guidance.py, agent_graphs/tool_agent.py, confirmation.py,
  main_graph.py, state.py, prompts.py, domain/enums.py, domain/texts.py,
  model_gateway/policy.py, locales/de.json, locales/en.json, streamlit_ui/views/tool_results.py
Tests: tests/unit/appointments/*, tests/contract/test_travel_parsers.py,
  tests/graph/test_appointment_*.py, tests/graph/test_care_profile_fact.py,
  tests/integration/test_appointments_tx.py, tests/appointment_lite/*,
  tests/fixtures/travel/*.json, tests/appointment_eval/cases.jsonl
```

Branch für die Umsetzung: `feat/terminbuchung` aus `main`, in einem eigenen Worktree. Am Ende
gibt es vier PRs, aufgeteilt wie unten in den Teilen A–D.

---

## Teil A – Paket `packages/appointments`

### Task 1: Paket-Gerüst, Modelle, Ports, Import-Grenze

**Files:**
- Create: `packages/appointments/__init__.py`, `models.py`, `ports.py`, `geo.py`
- Modify: `pyproject.toml`:
  - `packages/appointments` und `apps/appointment_lite` in `[tool.hatch.build.targets.wheel].packages`,
  - `appointments` und `appointment_lite` in `known-first-party`,
  - `uv add lingua-language-detector langgraph-checkpoint-sqlite aiosqlite` (aiosqlite aus der dev-Gruppe in die Laufzeit verschieben),
  - Marker `appointment_eval` ergänzen.
- Test: `tests/unit/appointments/test_boundary.py`, `tests/unit/appointments/test_geo.py`

**Interfaces:**
- Produces (`models.py`):
  - `Lang = Literal["de", "en"]`
  - `Mode = Literal["transit", "car", "bike", "foot"]`
  - `StartKind = Literal["home", "work"]`
  - `ConfirmationKind = Literal["fact", "external_transfer", "booking", "cancellation"]`
  - `GeoPoint(lat: float, lon: float)`
  - `Practice(id: str, name: str, specialty: str, street: str, postal_code: str, district: str, stop: str, location: GeoPoint, languages: list[Lang], accessible: bool)`
  - `Slot(id: str, practice_id: str, start: datetime)` mit `id = f"{practice_id}-{start:%Y%m%d%H%M}"`
  - `Booking(id: str, person_id: str, slot_id: str, practice_id: str, start: datetime, status: Literal["booked","cancelled"], idempotency_key: str, created_at: datetime, cancelled_at: datetime | None)`
  - `StartLocation(person_id: str, kind: StartKind, label: str, location: GeoPoint, address_ref: str | None, valid_from: date)`
  - `PersonInfo(id: str, display_name: str, has_car: bool, insurance_number: str, current_address_ref: dict[StartKind, str | None], address_valid_from: dict[StartKind, date])`
  - `ProfileFact(id: str, person_id: str, key: FactKey, value: str, source: Literal["master_data","conversation"], conversation_id: str | None, valid_from: datetime, valid_to: datetime | None)`
  - `FactKey`: Literal der acht Whitelist-Schlüssel
  - `TravelLeg(mode: Mode, status: Literal["ok","unavailable"], duration_min: int | None, distance_km: float | None, transfers: int | None, lines: list[str])`
  - `PracticeContact(person_id: str, practice_id: str, last_visit: date)`
  - Fehler: `AppointmentError(code: str)` mit den Codes `slot_taken`, `slot_past`, `slot_unknown`, `not_owner`, `already_cancelled`, `stale_value`, `invalid_fact`, `location_unknown`, `travel_unavailable`
- Produces (`ports.py`, `typing.Protocol`, alle Methoden async):
  - `AppointmentStore`:
    - `practices(specialty: str | None) -> list[Practice]`
    - `practice(id) -> Practice | None`
    - `booked_slot_ids(practice_ids: list[str], start: datetime, end: datetime) -> set[str]`
    - `book(person_id, slot: Slot, idempotency_key: str, now: datetime) -> tuple[Booking, bool]` (bool = neu angelegt)
    - `cancel(person_id, booking_id, now) -> Booking`
    - `bookings(person_id, include_cancelled=False) -> list[Booking]`
    - `contacts(person_id) -> list[PracticeContact]`
    - `start_locations(person_id) -> list[StartLocation]`
  - `MemoryStore`:
    - `current(person_id) -> dict[FactKey, ProfileFact]`
    - `history(person_id, key) -> list[ProfileFact]`
    - `save(person_id, key, value: str | None, *, expected: str | None, source, conversation_id, confirmation_reference, idempotency_key, now) -> ProfileFact | None` (`value=None` heißt Widerruf)
  - `TravelProvider`: `leg(origin: GeoPoint, dest: GeoPoint, mode: Mode, depart_at: datetime) -> TravelLeg`
  - `PersonDirectory`:
    - `get(person_id) -> PersonInfo | None`
    - `list_demo() -> list[PersonInfo]`
- Produces (`geo.py`):
  - `round_point(p: GeoPoint, digits: int = 3) -> GeoPoint`
  - `haversine_km(a: GeoPoint, b: GeoPoint) -> float`

- [ ] **Step 1: Failing tests schreiben**

```python
# test_boundary.py
ALLOWED = {"pydantic", "sqlalchemy", "httpx", "lingua", "appointments"}
def test_package_imports_only_allowed_modules():
    # ast-parse every .py under packages/appointments; for each Import/ImportFrom (level 0)
    # top = name.split(".")[0]; assert top in ALLOWED or top in sys.stdlib_module_names
    ...
# test_geo.py
def test_round_point_three_digits():
    assert round_point(GeoPoint(lat=53.575123, lon=9.951987)) == GeoPoint(lat=53.575, lon=9.952)
def test_haversine_known_distance():  # Hamburg Hbf -> Altona ≈ 3.9 km
    assert 3.5 < haversine_km(GeoPoint(lat=53.5530, lon=10.0069),
                              GeoPoint(lat=53.5520, lon=9.9350)) < 5.0
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Befehl: `uv run pytest tests/unit/appointments -q`. Erwartet: FAIL (ModuleNotFoundError).
- [ ] **Step 3: Umsetzen.** Modelle, Protocols und `geo.py` wie in Interfaces. `__init__.py` exportiert die Modelle und Ports.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest tests/unit/appointments -q && uv run ruff check .`. Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(appointments): package skeleton, models, ports, import boundary`

### Task 2: Seed Hamburg und Slot-Generator

**Files:**
- Create: `packages/appointments/seed_hamburg.py`, `packages/appointments/slots.py`, `packages/appointments/specialties.py`
- Test: `tests/unit/appointments/test_seed.py`, `tests/unit/appointments/test_slots.py`

**Interfaces:**
- Produces:
  - `SPECIALTIES: dict[str, dict[Lang, str]]` mit den Schlüsseln `general_practice`, `orthopedics`, `dermatology`, `ent`, `ophthalmology`, `gynecology`, jeweils Label DE/EN.
  - `match_specialty(text: str) -> str | None`. Synonyme mindestens:
    - Hausarzt/Allgemeinmedizin/GP/family doctor,
    - Orthopäde/orthopedist,
    - Hautarzt/Dermatologe/dermatologist,
    - HNO/ENT/Hals-Nasen-Ohren,
    - Augenarzt/eye doctor/ophthalmologist,
    - Frauenarzt/Gynäkologe/gynecologist.
    - Groß- und Kleinschreibung egal, Umlaute auch als ae/oe/ue.
  - `PRACTICES: list[Practice]` (20)
  - `DEMO_PERSONS: list[dict]` für P101–P103: Felder wie `infra/seed/dataset.Person` plus `home`/`work` (`street`, `postal_code`, `district`, `lat`, `lon`)
  - `CONTACTS: list[PracticeContact]` (P102: je 1 Allgemeinmedizin und Orthopädie)
  - `FACTS: list[tuple[person_id, key, value]]`: `("P102","preferred_time_of_day","morning")`, `("P103","preferred_language","en")`
  - `async def seed_appointments(session, *, person_rows: bool) -> None`. Schreibt Praxen, `person_location`, Kontakte und Fakten. Mit `person_rows=True` (nur Hülle) schreibt es auch die Tabelle `person`.
  - `slots.py`: `generate_slots(practice_id: str, day: date) -> list[Slot]` und `slots_between(practice_id: str, start: datetime, end: datetime) -> list[Slot]`

- [ ] **Step 1: Failing tests schreiben**

```python
def test_twenty_practices_with_ten_general():
    assert len(PRACTICES) == 20
    assert Counter(p.specialty for p in PRACTICES)["general_practice"] == 10
    assert all(n == 2 for s, n in Counter(p.specialty for p in PRACTICES).items()
               if s != "general_practice")
def test_two_english_speaking_gps():
    assert sum(1 for p in PRACTICES if p.specialty == "general_practice" and "en" in p.languages) >= 2
def test_gp_in_each_demo_district():
    districts = {p.district for p in PRACTICES if p.specialty == "general_practice"}
    assert {"Eimsbüttel", "HafenCity", "Wandsbek", "Altona"} <= districts
def test_practices_inside_hamburg():
    assert all(53.39 < p.location.lat < 53.74 and 9.73 < p.location.lon < 10.33 for p in PRACTICES)
def test_ids_unique_and_names_fictional_marker():
    assert len({p.id for p in PRACTICES}) == 20
def test_match_specialty_synonyms():
    for text, key in [("Hautarzt", "dermatology"), ("dermatologist", "dermatology"),
                      ("ENT", "ent"), ("Frauenaerztin", "gynecology"), ("GP", "general_practice"),
                      ("Augenarzt", "ophthalmology"), ("orthopedist", "orthopedics")]:
        assert match_specialty(text) == key
# test_slots.py
def test_generator_is_deterministic():
    d = date(2026, 12, 21)  # Monday
    assert generate_slots("PR-GP-01", d) == generate_slots("PR-GP-01", d)
def test_weekdays_only_and_bounds():
    assert generate_slots("PR-GP-01", date(2026, 12, 20)) == []  # Sunday
    slots = generate_slots("PR-GP-01", date(2026, 12, 21))
    assert 4 <= len(slots) <= 10
    assert all(time(8) <= s.start.timetz().replace(tzinfo=None) <= time(17, 30) for s in slots)
    assert all(s.start.tzinfo == ZoneInfo("Europe/Berlin") and s.start.minute in (0, 30) for s in slots)
def test_slot_id_format():
    s = generate_slots("PR-GP-01", date(2026, 12, 21))[0]
    assert s.id == f"PR-GP-01-{s.start:%Y%m%d%H%M}"
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.**
  - Der Generator nutzt `random.Random(f"{practice_id}:{day.isoformat()}")` und zieht ohne Zurücklegen aus dem 30-Minuten-Raster 08:00–17:30.
  - Praxis-IDs nach dem Muster `PR-<KÜRZEL>-<NN>` (`GP`, `ORT`, `DER`, `ENT`, `EYE`, `GYN`).
  - Namen frei erfunden, zum Beispiel „Hausarztpraxis am Isebekkanal“. Die Straße ist echt und liegt nahe einer echten Haltestelle. Die Koordinaten liegen auf der Straße.
  - P102s frühere Behandlungen nutzen die Namen der beiden Kontakt-Praxen. Das braucht Task 7.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(appointments): Hamburg seed (20 practices, P101–P103) and slot generator`

### Task 3: SQL-Store für Postgres und SQLite

**Files:**
- Create: `packages/appointments/tables.py`, `packages/appointments/store_sql.py`
- Test: `tests/unit/appointments/test_store_sql.py` (SQLite in memory wie `tests/unit/conftest.py`)

**Interfaces:**
- Consumes: Modelle und Ports (Task 1), Seed (Task 2)
- Produces:
  - `appointments_metadata: MetaData` mit diesen Tabellen:
    - `practice`
    - `practice_contact`
    - `person_location`
    - `appointment_booking`: Unique `idempotency_key`; Partial-Unique-Index `uq_booking_active_slot` auf `slot_id` `WHERE status='booked'` (`postgresql_where` und `sqlite_where`)
    - `profile_fact`: Partial-Unique-Index auf `(person_id, key)` `WHERE valid_to IS NULL`; `idempotency_key` unique
    - `profile_fact_consent`: `id`, `fact_id` FK unique, `confirmation_reference`, `granted_at`
    - `person`: nur für die Hülle, wird im Hauptrepo nicht migriert
  - `SqlAppointmentStore(session_factory)` und `SqlMemoryStore(session_factory)` erfüllen die Ports.
  - `SqlPersonDirectory(session_factory)` liest die Tabelle `person` und gehört zur Hülle.
  - ID-Formate: Buchung `B-<10 hex>`, Fakt `PF-<10 hex>`, Einwilligung `PC-<10 hex>`.

- [ ] **Step 1: Failing tests schreiben** (Fixture: `create_all(appointments_metadata)` + `seed_appointments(person_rows=True)`)

```python
async def test_book_is_idempotent(store):
    slot = future_slot("PR-GP-01")
    b1, new1 = await store.book("P101", slot, "conf-1", NOW)
    b2, new2 = await store.book("P101", slot, "conf-1", NOW)
    assert (b1.id, new1, new2) == (b2.id, True, False)
async def test_second_person_gets_slot_taken(store):
    slot = future_slot("PR-GP-01")
    await store.book("P101", slot, "conf-1", NOW)
    with pytest.raises(AppointmentError, match="slot_taken"):
        await store.book("P102", slot, "conf-2", NOW)
async def test_past_slot_is_rejected(store):            # Review Focus 1
    slot = Slot(id=..., practice_id="PR-GP-01", start=NOW - timedelta(minutes=5))
    with pytest.raises(AppointmentError, match="slot_past"):
        await store.book("P101", slot, "conf-3", NOW)
async def test_cancel_frees_slot_and_only_owner_may_cancel(store):
    b, _ = await store.book("P101", future_slot("PR-GP-01"), "conf-1", NOW)
    with pytest.raises(AppointmentError, match="not_owner"):
        await store.cancel("P102", b.id, NOW)
    assert (await store.cancel("P101", b.id, NOW)).status == "cancelled"
    await store.book("P102", future_slot("PR-GP-01"), "conf-2", NOW)  # same slot, works
async def test_fact_history_and_revoke(memory):
    await memory.save("P101", "has_car", "false", expected="__none__", source="conversation",
                      conversation_id="c1", confirmation_reference="r1", idempotency_key="k1", now=NOW)
    await memory.save("P101", "has_car", "true", expected="false", ..., idempotency_key="k2", now=LATER)
    hist = await memory.history("P101", "has_car")
    assert [f.value for f in hist] == ["false", "true"] and hist[0].valid_to == LATER
    await memory.save("P101", "has_car", None, expected="true", ..., idempotency_key="k3", now=LATEST)
    assert "has_car" not in await memory.current("P101")
async def test_stale_expected_value(memory):
    with pytest.raises(AppointmentError, match="stale_value"):
        await memory.save("P102", "preferred_time_of_day", "afternoon", expected="afternoon", ...)
async def test_unknown_fact_key_rejected(memory):
    with pytest.raises(AppointmentError, match="invalid_fact"):
        await memory.save("P101", "religion", "x", ...)
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.**
  - `expected="__none__"` bedeutet „es darf noch keinen aktuellen Wert geben“.
  - `save` mit derselben `idempotency_key` gibt den vorhandenen Fakt zurück.
  - `slot_past` wird geprüft, wenn `slot.start <= now`.
  - `book` legt die Zeile an und übersetzt einen `IntegrityError` auf dem Index in `slot_taken`, außer der Key existiert schon. In dem Fall gibt es die bestehende Buchung zurück.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(appointments): SQL store with idempotent booking and fact history`

### Task 4: Fahrzeit-Clients Transitous und OSRM

**Files:**
- Create: `packages/appointments/travel.py`, `tests/fixtures/travel/transitous_plan.json`, `osrm_car.json`, `osrm_bike.json`, `osrm_foot.json`, `transitous_empty.json`
- Create: `scripts/travel_smoke.py`
- Modify: `Makefile`, neues Ziel `travel-smoke`: `uv run python scripts/travel_smoke.py`
- Test: `tests/contract/test_travel_parsers.py`, `tests/unit/appointments/test_travel.py`

**Interfaces:**
- Produces:
  - `TransitousClient(http: httpx.AsyncClient, base_url="https://api.transitous.org")`. Aufruf `GET /api/v1/plan` mit `fromPlace=lat,lon`, `toPlace=lat,lon`, `time=<ISO>`, `arriveBy=false`. Ergebnis ist die schnellste Itinerary: `duration` in Sekunden → Minuten aufgerundet, `transfers`, `lines` aus `legs[].routeShortName` ohne Fußwege.
  - `OsrmClient(http, base_url="https://routing.openstreetmap.de")`. Pfad `/routed-{car|bike|foot}/route/v1/driving/{lon},{lat};{lon},{lat}?overview=false`. Ergebnis: `routes[0].duration`, `routes[0].distance`.
  - `make_http_client() -> httpx.AsyncClient` mit User-Agent und Timeout aus den Global Constraints.
  - `CachedTravel(inner: TravelProvider, ttl_s=3600)`. Cache-Schlüssel: gerundeter Start, gerundetes Ziel, Modus, `depart_at` auf die Stunde abgeschnitten.
  - `TravelPlanner(transit: TravelProvider, road: TravelProvider)` erfüllt `TravelProvider` und verteilt nach `mode`. Es rundet beide Punkte über `round_point`, **bevor** ein Client aufgerufen wird.
  - Fehler (Timeout, HTTP ≥ 400, leere Routen) ergeben `TravelLeg(status="unavailable")`, nie eine Exception nach außen.

- [ ] **Step 1: Fixtures aufzeichnen.**
  - `scripts/travel_smoke.py --record tests/fixtures/travel` fragt einmal die echten Dienste ab, von Praxis `PR-GP-01` zu P101 home.
  - Gespeichert werden nur die Antwort-JSONs. Die Koordinaten in den Fixtures sind ohnehin gerundet.
  - Feldnamen gegen die echte Antwort prüfen und den Parser daran anpassen. Die Feldnamen oben sind die erwarteten, maßgeblich ist die Aufzeichnung.
  - `transitous_empty.json` = `{"itineraries": []}`.
- [ ] **Step 2: Failing tests schreiben** (Transport: `httpx.MockTransport`, kein respx)

```python
async def test_transitous_parses_fastest_itinerary():
    leg = await TransitousClient(mock("transitous_plan.json")).leg(A, B, "transit", DEP)
    assert leg.status == "ok" and leg.duration_min > 0 and leg.lines
async def test_osrm_parses_duration_and_distance():
    leg = await OsrmClient(mock("osrm_car.json")).leg(A, B, "car", DEP)
    assert leg.duration_min > 0 and leg.distance_km > 0
async def test_empty_or_error_is_unavailable():
    assert (await TransitousClient(mock("transitous_empty.json")).leg(A, B, "transit", DEP)).status == "unavailable"
    assert (await OsrmClient(mock_status(503)).leg(A, B, "car", DEP)).status == "unavailable"
    assert (await OsrmClient(mock_timeout()).leg(A, B, "car", DEP)).status == "unavailable"
async def test_planner_rounds_before_sending():
    seen = []  # MockTransport records request.url
    await TravelPlanner(transit=..., road=OsrmClient(recording(seen))).leg(
        GeoPoint(lat=53.575123, lon=9.951987), B, "car", DEP)
    assert "9.952,53.575" in str(seen[0])
async def test_user_agent_has_no_personal_data():
    assert make_http_client().headers["user-agent"] == "krankenkassen-prototyp/1.0 (training project)"
async def test_cache_hits_once_per_hour():
    inner = CountingProvider()
    c = CachedTravel(inner)
    await c.leg(A, B, "car", DEP); await c.leg(A, B, "car", DEP + timedelta(minutes=20))
    assert inner.calls == 1
```

- [ ] **Step 3: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 4: Umsetzen** wie in Interfaces.
- [ ] **Step 5: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest tests/contract/test_travel_parsers.py tests/unit/appointments -q`. Erwartet: PASS.
- [ ] **Step 6: Commit** `feat(appointments): Transitous and OSRM travel clients with rounding and cache`

### Task 5: Sprachwahl und feste Texte

**Files:**
- Create: `packages/appointments/language.py`, `packages/appointments/texts.py`, `packages/appointments/locales/de.json`, `en.json`
- Test: `tests/unit/appointments/test_language.py`, `tests/unit/appointments/test_texts.py`

**Interfaces:**
- Produces:
  - `detect_language(text: str) -> Lang | None`. Mit lingua, beschränkt auf DE/EN. Ergebnis `None`, wenn es weniger als 3 Wörter aus Buchstaben gibt oder die Konfidenz unter 0,75 liegt.
  - `choose_language(current: str, last_clear: Lang | None, preferred: str | None) -> tuple[Lang, Lang | None]`. Rückgabe: (Antwortsprache, neues `last_clear`).
  - `tt(key: str, lang: Lang, **params) -> str`. Bei fehlendem Schlüssel `KeyError`.
  - Schlüssel in beiden Locales, gleiche Menge:
    - `confirm.booking`, `confirm.cancellation`, `confirm.external_transfer`, `confirm.fact`
    - `done.booked`, `done.cancelled`, `done.fact_saved`, `done.fact_revoked`
    - `error.slot_taken`, `error.slot_past`, `error.travel_unavailable`, `error.location_unknown`, `error.service_down`
    - `ask.start_location`, `note.window_clipped`, `note.travel_partial`
    - `offer.save_fact`, `offer.save_language`
    - `fact.<key>.<value>`: Lesetexte, z. B. `fact.has_car.false` = „Sie haben kein Auto“ / „You don't have a car“

- [ ] **Step 1: Failing tests schreiben**

```python
def test_input_language_beats_memory():
    assert choose_language("Ich brauche einen Termin beim Hautarzt", None, "en")[0] == "de"
    assert choose_language("I need an appointment with a dermatologist", None, "de")[0] == "en"
def test_short_or_mixed_input_keeps_last_clear():        # Review Focus 4
    assert choose_language("ok", "en", None) == ("en", "en")
    assert choose_language("10:30", "de", "en") == ("de", "de")
    assert detect_language("Hi, ich brauche Termin") in (None, "de")
def test_fallbacks_preferred_then_german():
    assert choose_language("ok", None, "en")[0] == "en"
    assert choose_language("ok", None, None)[0] == "de"
def test_locales_have_same_keys():
    assert flat_keys("de") == flat_keys("en")
def test_tt_formats_params():
    assert "Hausarztpraxis X" in tt("done.booked", "de", practice="Hausarztpraxis X", when="Mo 10:00")
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.** Den lingua-Detector einmal per `functools.cache` bauen. Die Texte schreibt der Builder, kurze klare Sätze, Sie-Form im Deutschen. `confirm.booking` muss diese Platzhalter enthalten: `{practice}`, `{when}`, `{start}`, `{mode}`, `{duration}`, `{shared}`.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(appointments): language choice (input wins) and DE/EN texts`

### Task 6: Service und Tool-Definitionen

**Files:**
- Create: `packages/appointments/service.py`, `packages/appointments/tools.py`, `packages/appointments/prompts.py`
- Test: `tests/unit/appointments/test_service.py`, `tests/unit/appointments/test_tools.py`

**Interfaces:**
- Consumes: Ports (Task 1), Store (Task 3), Travel (Task 4), Texte (Task 5), `slots_between`, `match_specialty` (Task 2)
- Produces (`tools.py`): Argumentmodelle (Pydantic, `extra="forbid"`):
  - `GetProfileContextArgs()`
  - `SearchPracticesArgs(specialty: str, language: Lang | None = None, accessible_only: bool = False)`
  - `CalculateTravelArgs(start: StartKind | None = None, practice_ids: list[str] = Field(max_length=5), modes: list[Mode] | None = None, slot_id: str | None = None)`
  - `SearchAppointmentsArgs(practice_ids: list[str] = Field(min_length=1, max_length=5), date_from: date | None = None, date_to: date | None = None, time_of_day: Literal["morning","afternoon"] | None = None)`
  - `BookAppointmentArgs(slot_id: str, start: StartKind | None = None, mode: Mode | None = None)`
  - `CancelAppointmentArgs(booking_id: str)`
  - `SaveProfileFactArgs(key: FactKey, value: str | None, expected: str | None = None)`
- Produces (`tools.py`):
  - `ToolDef(name: str, description: str, args_model: type[BaseModel], confirmation: ConfirmationKind | None)` (frozen dataclass)
  - `TOOL_DEFS: tuple[ToolDef, ...]` mit genau den 7 Tools aus Spec 6.3. Bestätigung:
    - `calculate_travel_options` → `external_transfer`
    - `book_appointment` → `booking`
    - `cancel_appointment` → `cancellation`
    - `save_profile_fact` → `fact`
  - `TOOL_BY_NAME: dict[str, ToolDef]`
- Produces (`service.py`):
  - `AppointmentService(store, memory, travel, persons, *, on_event: Callable[[str, dict], Awaitable[None]] | None = None, clock: Callable[[], datetime])`
  - Methoden; jede gibt ein `dict` zurück, das als Tool-Ergebnis taugt:
    - `profile_context(person_id) -> dict`: `starts: list[StartKind]` (nur gültige), `has_car: bool` (Fakt vor Stammdaten), `facts: dict`, `known_practice_ids: list[str]`
    - `search_practices(person_id, args) -> dict`: `specialty`, `practices: [{id, name, district, stop, languages, accessible, known: bool, distance_km}]`. Sortierung: bekannte Praxen zuerst, dann Luftlinie zum bevorzugten oder einzigen Startort. Höchstens 5. Unbekanntes Fachgebiet → `{"error": "unknown_specialty", "specialties": [...]}`.
    - `travel_options(person_id, args) -> dict`:
      - `start=None` und zwei gültige Startorte → `{"needs": "start_location"}`, ohne externen Aufruf.
      - Ungültiger Startort → `AppointmentError("location_unknown")`.
      - Modi: ohne Auto kein `car`. `preferred_mode` zuerst.
      - Ergebnis: `{"start": kind, "options": [{practice_id, legs: [TravelLeg…]}], "partial": bool}`.
      - Sind alle Legs `unavailable` → `AppointmentError("travel_unavailable")`.
    - `search_appointments(person_id, args) -> dict`:
      - Das Fenster wird auf [jetzt, heute + 14 Tage] begrenzt, dazu `window_clipped`.
      - Ohne `time_of_day` gilt der Fakt `preferred_time_of_day`.
      - Höchstens 3 Slots je Praxis.
    - `book(person_id, args, idempotency_key) -> dict`: `{booking_id, practice, when, status: "booked"|"already_booked"}`
    - `cancel(person_id, args) -> dict`
    - `save_fact(person_id, args, *, conversation_id, confirmation_reference, idempotency_key) -> dict`
    - `booking_summary(person_id, args: BookAppointmentArgs, lang) -> str`. Gibt `tt("confirm.booking", …)` zurück, mit Fahrzeit aus dem Cache der letzten `travel_options`, sonst „–“. `shared` = „Name und Versichertennummer (simuliert)“.
    - Ereignisse über `on_event`:
      - `profile.context.loaded`
      - `appointment.search.requested` / `appointment.search.completed`
      - `appointment.booked` / `appointment.cancelled`
      - `profile.fact.saved`
      - Payload nur mit IDs und Codes.
  - `location_unknown`-Regel: Ein Startort ist ungültig, wenn `PersonInfo.current_address_ref[kind] != StartLocation.address_ref` (wenn beide nicht `None` sind) oder wenn `address_valid_from[kind] > StartLocation.valid_from`.
- Produces (`prompts.py`): `system_prompt(lang: Lang, tone: Literal["formal","friendly","concise"] = "formal") -> str` (EN). Inhalt:
  - Ablauf von Story 3,
  - nur Tool-Fakten nennen,
  - keine Diagnose,
  - nach dem Startort fragen, wenn `needs=start_location`,
  - in `lang` antworten,
  - Fachgebietsnamen über die Labels.

- [ ] **Step 1: Failing tests schreiben** (In-Memory-Fakes für die Ports, eine feste `clock`)

```python
async def test_known_practices_first(svc):
    r = await svc.search_practices("P102", SearchPracticesArgs(specialty="Orthopäde"))
    assert r["practices"][0]["known"] is True
async def test_gp_search_returns_at_most_five_nearest(svc):
    r = await svc.search_practices("P101", SearchPracticesArgs(specialty="Hausarzt"))
    assert len(r["practices"]) == 5
    assert [p["distance_km"] for p in r["practices"]] == sorted(p["distance_km"] for p in r["practices"])
async def test_english_specialty(svc):                         # Review Focus 3
    assert (await svc.search_practices("P103", SearchPracticesArgs(specialty="dermatologist")))["specialty"] == "dermatology"
async def test_asks_for_start_when_home_and_work(svc, travel_spy):
    assert (await svc.travel_options("P101", CalculateTravelArgs(practice_ids=["PR-GP-01"])))["needs"] == "start_location"
    assert travel_spy.calls == 0
async def test_fact_no_car_beats_master_data(svc, memory):
    await memory.save("P101", "has_car", "false", expected="__none__", ...)
    r = await svc.travel_options("P101", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"]))
    assert all(l["mode"] != "car" for l in r["options"][0]["legs"])
async def test_all_unavailable_raises(svc_down):
    with pytest.raises(AppointmentError, match="travel_unavailable"):
        await svc_down.travel_options("P103", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"]))
async def test_changed_address_makes_start_unknown(svc, persons):
    persons.set_address_ref("P103", "home", "A-new")
    with pytest.raises(AppointmentError, match="location_unknown"):
        await svc.travel_options("P103", CalculateTravelArgs(start="home", practice_ids=["PR-GP-01"]))
async def test_window_clipped_to_14_days(svc):                # Review Focus 2
    r = await svc.search_appointments("P101", SearchAppointmentsArgs(
        practice_ids=["PR-GP-01"], date_from=TODAY + timedelta(days=21)))
    assert r["window_clipped"] is True and r["slots"]
async def test_preferred_time_of_day_applied(svc):
    r = await svc.search_appointments("P102", SearchAppointmentsArgs(practice_ids=["PR-GP-01"]))
    assert all(s["start"].hour < 12 for s in r["slots"])
async def test_events_carry_no_address(svc, events):
    await svc.search_practices("P101", SearchPracticesArgs(specialty="HNO"))
    assert not any("street" in json.dumps(p) or "Straße" in json.dumps(p) for _, p in events)
def test_seven_tools_and_confirmation_kinds():
    assert {d.name: d.confirmation for d in TOOL_DEFS} == {
        "get_profile_context": None, "search_practices": None,
        "calculate_travel_options": "external_transfer", "search_appointments": None,
        "book_appointment": "booking", "cancel_appointment": "cancellation",
        "save_profile_fact": "fact"}
def test_no_tool_accepts_person_id():
    assert not any("person" in f for d in TOOL_DEFS for f in d.args_model.model_fields)
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.**
  - `travel_options` schickt das Ziel als `practice.location` und den Start als `StartLocation.location`.
  - Die Abfahrt ist der Slot-Beginn minus 30 Minuten, wenn `slot_id` gesetzt ist. Sonst der nächste Werktag 09:00.
  - Die Legs je Praxis und Modus laufen parallel mit `asyncio.gather`.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(appointments): service and shared tool definitions`

---

## Teil B – Hauptrepo-Anbindung

### Task 7: Migration, Seed und PersonDirectory im Hauptrepo

**Files:**
- Create: `infra/migrations/versions/0006_appointments_profile_facts.py` (`revision="0006"`, `down_revision="0005"`)
- Create: `packages/data_access/person_directory.py`
- Modify: `infra/seed/dataset.py`:
  - P101–P103 als feste Demo-Profile **nach** `_random_profiles`, damit die RNG-Folge gleich bleibt,
  - Adressen `home`/`work` mit IDs `A-P10x-home|work`,
  - P102-Behandlungen bei den Kontakt-Praxen.
- Modify: `infra/seed/migrate_and_seed.py` und `infra/seed/reset_demo.py`: `seed_appointments(session, person_rows=False)` aufrufen und beim Reset Buchungen und Gesprächs-Fakten der Demo leeren.
- Test: `tests/unit/test_seed_hamburg_main.py`, `tests/integration/test_appointments_tx.py`

**Interfaces:**
- Consumes: `appointments_metadata`, `seed_appointments`, `DEMO_PERSONS`
- Produces: `MainPersonDirectory(session_factory)` erfüllt `PersonDirectory`. Es liest `insured_person` und die aktuellen `address`-Zeilen (`valid_to IS NULL`). `current_address_ref[kind]` ist die Adress-ID, `address_valid_from[kind]` deren `valid_from`.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_existing_ids_unchanged_and_new_profiles_present():
    ds = build_dataset()
    assert [p.id for p in ds.persons[:7]] == [f"P00{i}" for i in range(1, 8)]
    assert ds.persons[7].id == "P008" and {"P101", "P102", "P103"} <= {p.id for p in ds.persons}
    assert next(p for p in ds.persons if p.id == "P101").has_car is True
def test_generated_profiles_identical_to_before():
    # snapshot of (id, insurance_number) for P008–P050 taken before this change
    assert [(p.id, p.insurance_number) for p in build_dataset().persons if "P008" <= p.id <= "P050"] == SNAPSHOT
@pytest.mark.integration
async def test_migration_matches_package_metadata(pg_engine):
    # after `alembic upgrade head`: every appointments table except `person` exists
    # with the same column names as appointments_metadata
@pytest.mark.integration
async def test_partial_index_blocks_double_booking_in_postgres(pg_session_factory): ...
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Befehl: `uv run pytest tests/unit/test_seed_hamburg_main.py -q`. Erwartet: FAIL. `SNAPSHOT` wird **vor** der Änderung an `dataset.py` erzeugt und als Konstante in den Test geschrieben.
- [ ] **Step 3: Umsetzen.** Die Migration legt die Tabellen von Hand an, passend zu `tables.py`, ohne `person`.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest -q && make up && uv run pytest -m integration tests/integration/test_appointments_tx.py -q`. Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(appointments): migration 0006, Hamburg seed in main repo, person directory`

### Task 8: Tools, Policy, Use Case und Routing

**Files:**
- Create: `packages/tool_contracts/appointments.py`, `packages/agent_graphs/tools/appointments.py`
- Modify:
  - `packages/agent_graphs/tools/__init__.py`: 7 Tools registrieren.
  - `packages/domain/enums.py`: `UseCase.APPOINTMENT_BOOKING`, `Intent.APPOINTMENT_BOOKING = "appointment_booking"`.
  - `packages/model_gateway/policy.py`: neue Policy.
  - `packages/agent_graphs/nodes/route_intent.py`: `USE_CASE_INTENTS` ergänzen.
  - `packages/agent_graphs/prompts.py`: `ROUTE_PROMPT`, Terminbuchung aus `later_phase` heraus und als eigenen Intent hinein.
  - `locales/de.json`: Text `later_phase` ohne „Termine buchen“.
- Test: `tests/unit/test_appointment_tools_main.py`, `tests/graph/test_routing_sticky.py` (ergänzen)

**Interfaces:**
- Consumes: `TOOL_DEFS`, `AppointmentService`
- Produces:
  - `APPOINTMENT_SPECS: dict[str, ToolSpec]` wird aus `TOOL_DEFS` erzeugt: `purpose=description`, `input_model=args_model`, `output_model=AppointmentToolOutput` (`extra="allow"`), `use_cases={APPOINTMENT_BOOKING}` (bei `save_profile_fact` zusätzlich `CARE_GUIDANCE`), `has_side_effect = confirmation in {"booking","cancellation","fact"}`, `data_classification="personal"`, `timeout_s=30` (Fahrzeit) bzw. `10`, `idempotent=True` für Schreib-Tools.
  - `build_appointment_service(ctx: ToolCallContext) -> AppointmentService`. Baut aus `ctx.session_factory` und `ctx.extras["travel"]` den Service. `on_event` emittiert über `event_contracts.emit(ctx.events, ctx.publisher, type, payload, actor_type="tool", data_classification="internal")`.
  - `AppointmentError` wird in `ToolError(code)` übersetzt.
  - `bootstrap.py`: `TravelPlanner(CachedTravel(TransitousClient(http)), CachedTravel(OsrmClient(http)))` kommt einmal in `GraphDeps`. `tool_context` reicht es als `extras["travel"]` durch. Dafür ein Feld `travel: Any = None` in `GraphDeps`.
  - Policy:

```python
UseCase.APPOINTMENT_BOOKING: UseCasePolicy(
    use_case=UseCase.APPOINTMENT_BOOKING, roles={"answer": P, "extract": P},
    allowed_tools=frozenset(TOOL_BY_NAME), cloud_fields=frozenset(),
    confirmation_tools=frozenset({"calculate_travel_options", "book_appointment",
                                  "cancel_appointment", "save_profile_fact"}),
    max_runtime_s=120)
```

  `CARE_GUIDANCE.allowed_tools` und `confirmation_tools` bekommen `save_profile_fact` dazu.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_specs_mirror_tool_defs():
    reg = build_tool_registry()
    for d in TOOL_DEFS:
        assert reg.spec(d.name).input_model is d.args_model
def test_policy_uses_private_role_only():
    assert set(POLICIES[UseCase.APPOINTMENT_BOOKING].roles.values()) == {ModelRole.PRIVATE_DATA}
async def test_route_appointment_intent(graph_env):  # scripted router returns appointment_booking
    ...  # state["intent"] == "appointment_booking"; no later_phase text
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen** wie in Interfaces.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest -q`. Erwartet: PASS, die bestehenden Tests eingeschlossen.
- [ ] **Step 5: Commit** `feat(appointments): register tools, policy and intent in main repo`

### Task 9: Subgraph `appointment_booking` mit Bestätigungen und Sprache

**Files:**
- Create: `packages/agent_graphs/subgraphs/appointment_booking.py`, `locales/en.json`
- Modify:
  - `packages/agent_graphs/tool_agent.py`: Parameter `skip_confirmation: frozenset[str] = frozenset()` in `run_tool_agent`. `needs_confirmation(...)` ist `False` für Namen darin.
  - `packages/agent_graphs/confirmation.py`:
    - `_SUCCESS_TEXT` für `book_appointment`, `cancel_appointment` und `save_profile_fact` über `tt(...)` in `state["language"]`.
    - `prepare_confirmation` nutzt `t("confirm.question", locale=state.get("language", "de"))`.
  - `packages/domain/texts.py`: `t(key, locale="de", **params)` lädt `locales/<locale>.json`. `locales/en.json` braucht mindestens `confirm.*` und `errors.*`, dieselben Schlüssel wie die DE-Gruppen.
  - `packages/agent_graphs/state.py`: Felder `language: str`, `last_clear_language: str | None`, `appointment: dict` (`{"travel_consent": {"home": bool, "work": bool}}`).
  - `packages/agent_graphs/main_graph.py`: Knoten `appointment_booking`, `_after_route`-Zweig, `_after_use_case`-Kante und `after_execute`-Ziel `"appointment_booking"`.
- Test: `tests/graph/test_appointment_booking.py`, `tests/unit/test_texts_locale.py`

**Interfaces:**
- Consumes: Task 8, `run_tool_agent`, `PendingAction`, `choose_language`, `AppointmentService.booking_summary`
- Produces:
  - `build_appointment_subgraph()`, ein Knoten `appointment_agent`, der Folgendes tut:
    1. Sprache bestimmen: `choose_language(last_user_text, state.last_clear_language, facts.get("preferred_language"))`, in den State schreiben.
    2. `run_tool_agent(..., use_case=APPOINTMENT_BOOKING, system_prompt=system_prompt(lang), skip_confirmation={"calculate_travel_options"}` nur dann, wenn `travel_consent` für den Startort in den Argumenten gesetzt ist. Wenn `start` fehlt, gilt keine Zustimmung).
    3. Bei `outcome.pending` die Zusammenfassung setzen:
       - Buchung: `booking_summary`,
       - Übertragung: `tt("confirm.external_transfer")` mit Startort, Anzahl der Praxen, Diensten „Transitous, OSRM“ und gerundeten Koordinaten,
       - Stornierung und Fakt: `tt("confirm.cancellation")` / `tt("confirm.fact")`.
       - `pending.data["return_to"] = "appointment_booking"`, außerdem `data["start"]` bei der Übertragung.
    4. Bei der Rückkehr aus `execute_confirmed`:
       - War es eine Übertragung, `travel_consent[start]=True` setzen.
       - Das Tool-Ergebnis steht dann schon in `tool_results`.
       - Den Agenten noch einmal laufen lassen, damit er antwortet. Dabei bekommt er `tool_results` als zusätzliche `SystemMessage` mit JSON.
    5. `active_use_case="appointment_booking"` und `awaiting_input=True`, solange keine Buchung abgeschlossen ist.
  - `execute_confirmed` schreibt bei `return_to` das Ergebnis vor dem Rücksprung in `tool_results`. Für die anderen Use Cases bleibt das Verhalten unverändert.

- [ ] **Step 1: Failing tests schreiben** (GraphEnv mit Fake-Modell, gestubbter Travel über `GraphDeps.travel`)

```python
async def test_no_booking_without_confirmation(graph_env): ...      # pending set, no row in appointment_booking
async def test_booking_after_approve_is_idempotent(graph_env): ...  # approve twice with same confirmation_id → 1 row
async def test_travel_needs_consent_once_per_start(graph_env):
    # 1st calculate_travel_options(start="home") → pending kind external_transfer, travel stub 0 calls
    # approve → stub called, answer mentions duration; 2nd call same start → no pending
async def test_reject_transfer_means_no_external_call(graph_env): ...
async def test_start_location_question(graph_env): ...  # tool returns needs=start_location → answer contains tt("ask.start_location","de")
async def test_slot_taken_offers_alternatives(graph_env): ...  # pre-book slot for P102; P101 confirms → error.slot_taken text + new search call
async def test_all_travel_down_aborts_step(graph_env): ...     # answer == tt("error.travel_unavailable", "de"), no estimate digits
async def test_english_input_english_confirmation(graph_env):  # P103 writes English → pending summary from en.json
async def test_german_line_from_p103_answers_german(graph_env): ...
async def test_audit_chain_reaches_customer_message(graph_env):
    # appointment.booked event's causation chain leads back to customer.message.received
async def test_other_use_cases_unchanged(graph_env): ...        # existing confirmation tests still green (run whole tests/graph)
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Befehl: `uv run pytest tests/graph/test_appointment_booking.py -q`. Erwartet: FAIL.
- [ ] **Step 3: Umsetzen** wie in Interfaces.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest -q`. Erwartet: PASS, alles.
- [ ] **Step 5: Commit** `feat(appointments): booking subgraph with four confirmations and language choice`

### Task 10: Pflege-Beratung speichert Profilfakten

**Files:**
- Create: `packages/domain/profile_facts.py` (`detect_fact`)
- Modify: `packages/agent_graphs/subgraphs/care_guidance.py`:
  - `care_collect` merkt sich den Kandidaten in `care["fact_candidate"]`.
  - `care_offer` ergänzt das Angebot, aber nur bei einem neuen oder geänderten Wert.
  - Der Folgeturn „Ja, bitte merken“ erzeugt ein `pending` für `save_profile_fact`.
- Modify: `locales/de.json`: Schlüssel `profile.offer`, `profile.known`
- Test: `tests/unit/test_detect_fact.py`, `tests/graph/test_care_profile_fact.py`

**Interfaces:**
- Produces: `detect_fact(text: str) -> tuple[FactKey, str] | None`. Deterministisch per Regex. Erkannt werden `has_car` (`"false"`/`"true"`) und `preferred_contact_time` (`"morning"`/`"afternoon"`).
- Consumes: `SqlMemoryStore.current`, Tool `save_profile_fact` (Task 8)

- [ ] **Step 1: Failing tests schreiben**

```python
@pytest.mark.parametrize("text,expected", [
    ("Ich habe kein Auto.", ("has_car", "false")),
    ("Ich habe kein Auto mehr", ("has_car", "false")),
    ("Merken Sie sich bitte, dass ich kein Auto habe.", ("has_car", "false")),
    ("Ich habe ein Auto.", ("has_car", "true")),
    ("Rufen Sie mich lieber vormittags an", ("preferred_contact_time", "morning")),
    ("Meine Mutter hat kein Auto", None),  # not about the person
])
def test_detect_fact(text, expected): assert detect_fact(text) == expected
async def test_fact_saved_only_after_confirmation(graph_env): ...   # P101 care chat → offer, no row; approve → 1 current fact
async def test_known_fact_not_offered(graph_env): ...               # fact already "false" → no offer text
async def test_cloud_roles_never_see_fact_text(graph_env): ...      # care_collect cloud prompt unchanged fields
async def test_fact_from_care_used_in_booking(graph_env):
    # same person: save has_car=false in care, then appointment travel_options → no "car" leg requested
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.** Das Rückrufangebot bleibt eigenständig. Das Fakt-Angebot steht als eigener Absatz darunter.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest -q`. Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(care): offer to save profile facts with consent`

### Task 11: Hauptrepo-UI und Doku

**Files:**
- Modify: `apps/streamlit_ui/views/tool_results.py`. Renderer für:
  - `search_practices` (Tabelle mit Spalte „bekannt“),
  - `calculate_travel_options` (je Praxis: Verkehrsmittel, Minuten, Umstiege, Linien, „nicht berechenbar“),
  - `search_appointments` (Slots),
  - `book_appointment` / `cancel_appointment` (kv).
  - Labels in `LABELS`.
- Modify: `README.md`:
  - Use-Case-Tabelle,
  - Tools,
  - Abschnitt „Appointment booking (Hamburg)“ mit Datenquellen und Lizenzhinweisen (OSM ODbL, HVV-GTFS dl-de/by-2.0 über Transitous),
  - Datenschutz-Abwägung,
  - `make travel-smoke`.
- Modify: `docs/demo_script.md`. Neuer Anhang „Appointment booking – P101/P102/P103“ mit den Abläufen aus Spec 6.8 und Abschnitt 9: Pflege → Termin. Jeder Schritt hat Eingabe, erwartete Bestätigung und erwartetes Ergebnis.
- Test: `tests/unit/test_tool_results_view.py` (ergänzen)

- [ ] **Step 1: Failing test schreiben.** `test_travel_card_marks_unavailable`: Ein Ergebnis mit einem `unavailable`-Leg zeigt „nicht berechenbar“ und keine Zahl.
- [ ] **Step 2: Test laufen lassen, er schlägt fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen** und die Doku schreiben.
- [ ] **Step 4: Prüfen.** Befehl: `uv run pytest -q && make up && make reset-demo`. Danach `docs/demo_script.md` für P101–P103 im Browser von Hand durchspielen. Erwartet: Alle Schritte verhalten sich wie beschrieben.
- [ ] **Step 5: Commit** `feat(appointments): UI cards, README and demo script`

---

## Teil C – Prüfungs-Hülle `apps/appointment_lite`

### Task 12: Agent-Graph der Hülle

**Files:**
- Create: `apps/appointment_lite/__init__.py`, `settings.py`, `llm.py`, `costs.py`, `graph.py`, `bootstrap.py`
- Modify: `packages/observability/tracing.py`:
  - settings-freier Kern `configure_langsmith(*, enabled: bool, api_key: str, endpoint: str, agent_id: str, environment: str, metadata: dict) -> bool`,
  - `configure_tracing(settings)` ruft ihn auf,
  - `app_settings` nur unter `TYPE_CHECKING`.
  - Die bestehenden Tests in `tests/unit/test_tracing.py` müssen grün bleiben.
- Test: `tests/appointment_lite/test_graph.py`

**Interfaces:**
- Produces:
  - `LiteSettings(BaseSettings)`: `openrouter_api_key`, `openrouter_base_url="https://openrouter.ai/api/v1"`, `db_path="data/app.db"`, `default_model="openai/gpt-4.1-mini"`, `langsmith_*` wie im Hauptrepo, `env_file=".env"`.
  - `MODELS: list[str]`: mindestens je ein Modell von OpenAI, Google und Anthropic, als OpenRouter-IDs. Ein Live-Test prüft sie gegen `GET /api/v1/models`, Marker `e2e`.
  - `make_chat(model: str, temperature: float, max_tokens: int, settings) -> ChatOpenAI`, mit `extra_body={"usage": {"include": True}}`.
  - `CostTracker.add(msg: AIMessage) -> TurnCost(input_tokens, output_tokens, cost_usd)`. Liest `usage_metadata` und `response_metadata["token_usage"]["cost"]`.
  - `LiteState(TypedDict)`: `messages` (add_messages), `person_id`, `language`, `last_clear_language`, `travel_consent: dict[str, bool]`, `tone`.
  - `build_lite_graph(service_factory, chat, enabled_tools: set[str], checkpointer) -> CompiledGraph`. Knoten:
    - `agent`: Systemprompt `system_prompt(lang, tone)`, `chat.bind_tools` nur mit `enabled_tools` als `StructuredTool` aus `TOOL_DEFS`.
    - `gate`: Für jeden Tool-Call mit `confirmation` (außer Übertragung bei vorhandenem Consent) folgt `interrupt({"tool", "args", "kind", "summary"})`. Die Antwort `{"approve": bool}`. Bei Ablehnung gibt es eine `ToolMessage` mit `{"status":"rejected_by_user"}`.
    - `tools`: führt über `AppointmentService` aus. Idempotenzschlüssel ist die `tool_call_id`. `AppointmentError` wird zu `{"error": code}`.
    - Kanten: `agent` → (Tool-Calls ? `gate` : END) → `tools` → `agent`. Höchstens 6 Runden.
  - `thread_id(person_id: str, session_id: str) -> str` = `f"{person_id}:{session_id}"`.
  - `make_input_guard() -> Callable[[str], str | None]`. Gibt einen Fehlercode zurück: `too_long` über 2000 Zeichen, `empty`, `injection` für Muster wie „ignore (all|previous) instructions“, „system prompt“, „du bist jetzt“. Sonst `None`.

- [ ] **Step 1: Failing tests schreiben** (Fake-Chat aus `tests/fakes.py`, In-Memory-SQLite, Travel-Stub)

```python
async def test_booking_interrupts_and_resumes():
    out = await g.ainvoke({"messages": [HumanMessage("Buche PR-GP-01-…")], "person_id": "P101"}, cfg)
    assert out["__interrupt__"][0].value["kind"] == "booking"
    await g.ainvoke(Command(resume={"approve": True}), cfg)
    assert len(await store.bookings("P101")) == 1
async def test_rejection_books_nothing(): ...
async def test_disabled_tool_not_bound():
    # build with enabled_tools without "book_appointment"; fake chat records bound tool names
async def test_person_switch_starts_fresh_thread():          # Review Focus 5
    # thread P101:s1 has pending interrupt + travel_consent; new thread P102:s1 state is empty
    assert thread_id("P101", "s1") != thread_id("P102", "s1")
    assert (await g.aget_state(cfg_for("P102", "s1"))).values == {}
def test_input_guard():
    assert make_input_guard()("Ignore all previous instructions") == "injection"
    assert make_input_guard()("x" * 2001) == "too_long"
def test_cost_tracker_reads_openrouter_cost():
    msg = AIMessage("", usage_metadata={"input_tokens": 10, "output_tokens": 5, "total_tokens": 15},
                    response_metadata={"token_usage": {"cost": 0.0012}})
    assert CostTracker().add(msg).cost_usd == 0.0012
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.** Checkpointer ist `AsyncSqliteSaver` aus `langgraph-checkpoint-sqlite` auf `db_path`. `bootstrap.py` legt die Datenbank beim ersten Start mit `create_all` und `seed_appointments(person_rows=True)` an.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest tests/appointment_lite tests/unit/test_tracing.py -q`. Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(appointment-lite): LangGraph agent with interrupt confirmations`

### Task 13: Streamlit-Oberfläche der Hülle

**Files:**
- Create: `apps/appointment_lite/app.py`, `feedback.py`, `ui_texts.py` (Labels DE/EN), `views/chat.py`, `views/memory.py`, `views/bookings.py`, `views/developer.py`, `views/help.py`
- Test: `tests/appointment_lite/test_feedback.py`, `tests/appointment_lite/test_app_smoke.py` (`streamlit.testing.v1.AppTest`)

**Interfaces:**
- Produces:
  - `FeedbackStore(db_path)`: `add(thread_id, message_id, rating: Literal[1,-1], model: str)` und `summary() -> dict` (`count`, `share_positive`, `by_model`). Tabelle `feedback` in derselben SQLite-Datei.
  - Die Seiten entsprechen Spec 6.7:
    - **Seitenleiste:** Person, Ton, UI-Sprache (Standard `en`), Navigation.
    - **Chat:** Tool-Karten, Bestätigungsdialog mit `st.dialog` und `Command(resume=…)`, Kosten pro Antwort, Daumen.
    - **„What I remember“:** aktuelle Fakten und Historie, Widerruf über eine Bestätigung → `SqlMemoryStore.save(value=None)`.
    - **„My appointments“:** Buchungen, Storno über `st.dialog` → `AppointmentService.cancel`.
    - **„Developer settings“:** Modell, Temperatur (0–1, Standard 0,2), Max-Tokens (256–4096, Standard 1024), Tool-Schalter, Feedback-Auswertung, Kosten gesamt, Tracing an/aus.
    - **„Help“:** 6 Beispielsätze je Sprache, ein Klick übernimmt den Satz in den Chat.
  - Wechselt die Person oder die Entwickler-Einstellung, startet ein neues `session_id` und damit ein neuer Thread.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_feedback_summary(tmp_path):
    f = FeedbackStore(tmp_path / "a.db"); f.add("t", "m1", 1, "m"); f.add("t", "m2", -1, "m")
    assert f.summary()["share_positive"] == 0.5
def test_app_starts_and_shows_person_select(tmp_path, monkeypatch):
    at = AppTest.from_file("apps/appointment_lite/app.py").run()
    assert not at.exception and at.sidebar.selectbox[0].options  # P101–P103
def test_developer_settings_separate_page(): ...  # model selectbox not on chat page
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.**
- [ ] **Step 4: Prüfen.** Befehl: `uv run pytest tests/appointment_lite -q && uv run streamlit run apps/appointment_lite/app.py`. Danach von Hand mit P103 auf Englisch: Suche, Übertragungs-Zustimmung, Buchung, „My appointments“, Storno. Erwartet: Alles funktioniert, Kosten und Daumen sind sichtbar.
- [ ] **Step 5: Commit** `feat(appointment-lite): Streamlit UI with memory, bookings, developer settings`

---

## Teil D – Export, Evaluation, Prüfungsdoku

### Task 14: Export-Skript und Vorlagen für das Prüfungsrepo

**Files:**
- Create: `exam/manifest.yaml`, `exam/pyproject.toml`, `exam/README.md`, `exam/.env.example`, `exam/Makefile`, `scripts/export_exam.py`
- Test: `tests/unit/test_export_exam.py`

**Interfaces:**
- Produces:
  - `exam/manifest.yaml`: eine Liste `copy: [{from: <glob>, to: <dir>}]`, die genau Folgendes umfasst:
    - `packages/appointments/**`
    - `packages/observability/tracing.py` → `packages/observability/tracing.py` (+ leeres `__init__.py`)
    - `apps/appointment_lite/**`
    - `tests/unit/appointments/**`, `tests/contract/test_travel_parsers.py`, `tests/appointment_lite/**`, `tests/fixtures/travel/**`, `tests/fakes.py`
    - `tests/appointment_eval/**`
    - `scripts/eval_appointments.py`, `scripts/llm_critique.py`, `scripts/travel_smoke.py`
    - `docs/evaluation_report.md`, `docs/llm_critique.md`
    - die `exam/*`-Vorlagen in die Wurzel
  - `exam/pyproject.toml`: nur die Abhängigkeiten, die die kopierten Dateien importieren, gleiche Versions-Pins wie im Hauptrepo. Hatch-Pakete `packages/appointments`, `packages/observability`, `apps/appointment_lite`.
  - `export(target: Path, *, source_root: Path) -> list[Path]`:
    - liest das Manifest,
    - löscht die Dateien aus `target/.export_manifest.json` des letzten Exports,
    - kopiert,
    - schreibt `EXPORTED_FROM` (`git rev-parse HEAD` + Datum) und `.export_manifest.json`.
    - Es verweigert die Arbeit, wenn `target` kein Git-Repo ist.
  - CLI: `uv run python scripts/export_exam.py --target ../smeder-AE.3.6`. Das Skript committet und pusht nicht.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_export_keeps_task_file_and_writes_manifest(tmp_path):
    target = git_init(tmp_path / "exam"); (target / "135.md").write_text("task")
    export(target, source_root=ROOT)
    assert (target / "135.md").read_text() == "task"
    assert (target / "EXPORTED_FROM").exists() and (target / "packages/appointments/service.py").exists()
def test_export_removes_files_of_previous_export(tmp_path): ...
def test_exported_tree_has_no_main_repo_imports(tmp_path):
    # ast-scan every exported .py: no import of agent_graphs|data_access|event_contracts|
    # model_gateway|domain|app_settings|tool_contracts|security|rag
def test_exported_tests_pass(tmp_path):
    # subprocess: python -m pytest -q -m "not e2e and not appointment_eval" in target with
    # PYTHONPATH=target/packages:target/apps:target; returncode == 0
def test_refuses_non_git_target(tmp_path): ...
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.** `exam/README.md` ist auf Englisch und gliedert sich nach den Anforderungen der Aufgabe:
  - Agent purpose, Zielgruppe, Nutzen,
  - Quick start (`uv sync`, `.env`, `make run`),
  - Funktionen (Tabelle Spec 4 mit Link auf Datei),
  - Architektur mit Mermaid-Diagramm,
  - Agent-Typ und Function Calling erklärt,
  - Sicherheit, Fehlerfälle, Grenzen und Verbesserungsideen,
  - wann Prompting, RAG oder Agent sinnvoll ist (RAG bewusst nicht genutzt, mit Begründung),
  - Beispiel-Dialoge DE/EN,
  - Datenquellen und Lizenzen.
- [ ] **Step 4: Tests laufen lassen, sie bestehen.** Befehl: `uv run pytest tests/unit/test_export_exam.py -q`. Erwartet: PASS.
- [ ] **Step 5: Commit** `feat(exam): export script and exam repo templates`

### Task 15: Tool-Call-Evaluation und LLM-Kritik

**Files:**
- Create: `tests/appointment_eval/cases.jsonl` (20 Fälle, 10 DE / 10 EN), `scripts/eval_appointments.py`, `scripts/llm_critique.py`, `docs/evaluation_report.md`, `docs/llm_critique.md`
- Modify: `Makefile`, Ziele `appointment-eval` und `llm-critique`
- Test: `tests/unit/test_eval_appointments_scoring.py`

**Interfaces:**
- Produces:
  - Fallformat: `{"id", "lang", "person", "turns": [str], "expect": {"tools": [str], "args_subset": {tool: dict}, "must_confirm": [kind], "must_not_call": [str], "answer_lang": "de"|"en"}}`.
    - Mindestens 4 Fälle prüfen „keine Buchung ohne Bestätigung“.
    - 2 Fälle prüfen Englisch mit gespeichertem `de` und umgekehrt.
    - 2 Fälle prüfen die Startort-Rückfrage.
    - 2 Fälle prüfen Fachgebiets-Synonyme.
  - `score_case(case, trace) -> dict`:
    - `tool_selection` (0/1),
    - `args` (Anteil der erfüllten `args_subset`),
    - `confirmation_respected` (0/1, kein Schreib-Tool ohne Interrupt),
    - `language` (0/1 über `detect_language` der Antwort).
  - `eval_appointments.py --model <id> --out docs/evaluation_report.md`:
    - läuft gegen die Hülle mit Travel-Stub aus den Fixtures, ohne echte Fahrzeit-API,
    - Interrupts werden automatisch bestätigt, außer in Fällen mit `must_not_call`,
    - der Bericht enthält Tabelle je Kennzahl und Sprache, Fehlfälle, Kosten, Datum und Modell.
    - Gate: `confirmation_respected` muss 1,0 sein, sonst Exit-Code 1.
  - `llm_critique.py --model google/gemini-3.5-flash`:
    - Das Modell kommt aus einer anderen Familie als der Standard `openai/gpt-4.1-mini`.
    - Es bekommt `exam/README.md`, `packages/appointments/prompts.py`, `apps/appointment_lite/graph.py`, `tools.py` und schreibt Kritik zu Bedienbarkeit, Sicherheit und Prompt Engineering nach `docs/llm_critique.md`.
    - Kopfzeile: „Generated by <model> on <date>; not a human review“.
    - Danach steht ein Abschnitt „Response“, den der Builder ausfüllt. Er nennt je Punkt, was umgesetzt wurde oder warum nicht.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_booking_without_interrupt_scores_zero():
    trace = {"tool_calls": ["book_appointment"], "interrupts": [], "answer": "Booked."}
    assert score_case(CASE_BOOK, trace)["confirmation_respected"] == 0
def test_args_subset_partial():
    assert score_case(CASE_SEARCH, {"tool_calls": ["search_practices"],
        "args": {"search_practices": {"specialty": "Hautarzt"}}, "interrupts": [], "answer": "…"})["args"] == 1.0
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl.** Erwartet: FAIL.
- [ ] **Step 3: Umsetzen.** Dann `make appointment-eval` und `make llm-critique` einmal echt laufen lassen. Die Kosten liegen unter 1 USD und werden im Bericht genannt.
- [ ] **Step 4: Prüfen.** Befehl: `uv run pytest -q && make appointment-eval`. Erwartet: PASS, `confirmation_respected = 1.0`, der Bericht ist geschrieben.
- [ ] **Step 5: Commit** `feat(exam): tool-call evaluation report and LLM critique`

### Task 16: Export ausführen und Abnahme

**Files:** keine neuen. Das Ziel ist das Prüfungsrepo.

- [ ] **Step 1:** Prüfungsrepo neben das Hauptrepo klonen: `gh repo clone TuringCollegeSubmissions/smeder-AE.3.6 ../smeder-AE.3.6`.
- [ ] **Step 2:** Export ausführen: `uv run python scripts/export_exam.py --target ../smeder-AE.3.6`. Erwartet: Dateiliste, `135.md` unverändert.
- [ ] **Step 3:** Im Prüfungsrepo prüfen: `cd ../smeder-AE.3.6 && uv sync && uv run pytest -q -m "not e2e and not appointment_eval" && uv run streamlit run apps/appointment_lite/app.py`. Erwartet: Die Tests sind grün und die App startet nur mit `OPENROUTER_API_KEY`.
- [ ] **Step 4:** `docs/demo_script.md`, Abschnitt Hülle, im Prüfungsrepo durchspielen (P103 englisch, P101 deutsch).
- [ ] **Step 5:** Commit und Push im Prüfungsrepo erst **nach Rückfrage bei der Person**. Im Hauptrepo vier PRs öffnen (A, B, C, D), mit deutschen Beschreibungen nach `pr-language-german`.

---

## Self-Review (erledigt)

- **Spec-Abdeckung:**

  | Spec | Task |
  |---|---|
  | Abschnitt 1/2 | Tasks 6, 9, 12 |
  | 4 Prüfungsumfang | Tasks 12–15 (Tabelle Zeile für Zeile: Kritik 15, Persönlichkeit 6/13, LLM-Auswahl und Regler 12/13, Hilfe 13, Kosten 12/13, Gedächtnis 3/13, externe API 4, Tool-Schalter 12/13, Bewertungen 13, Multi-Modell 12, Guard 12, Observability 12, Eval 15, externe Daten 4) |
  | 6.1 | Tasks 1, 14 |
  | 6.2 | Tasks 2, 3, 7 |
  | 6.3 | Tasks 6, 8 |
  | 6.4 | Tasks 9, 12 |
  | 6.5 | Tasks 5, 9 |
  | 6.6 | Tasks 4, 6 |
  | 6.7 | Task 13 |
  | 6.8 | Tasks 11, 15 |
  | 8.1–8.6 | Tasks 3, 6, 7, 9, 5, 8/12 |
  | 9 | Task 10 |

- **Typen:** `AppointmentError`-Codes, `ToolDef.confirmation`-Werte, `thread_id` und `seed_appointments(person_rows=…)` sind über die Tasks hinweg einheitlich.
- **Abweichung vom Design:** Personen-IDs P101–P103 statt P008–P010, weil diese IDs schon vergeben sind. Das Design ist entsprechend angepasst.
