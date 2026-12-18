# Design: Terminbuchungsservice Hamburg (Story 3) für Hauptrepo und Sprint-3-Prüfung

**Datum:** 18. Dezember 2026
**Status:** Entwurf zur Freigabe
**Betrifft:** neues Paket `packages/appointments`, neue App `apps/appointment_lite`,
`scripts/export_exam.py`, Hauptgraph, Seed, Migration, Locales, `docs/demo_script.md`,
Prüfungsrepo `TuringCollegeSubmissions/smeder-AE.3.6`

## 1. Absicht

Eine versicherte Person sucht im Chat einen Arzttermin in Hamburg und bucht ihn simuliert.
Dabei berücksichtigt der Agent:

- frühere Arztkontakte,
- den Startort (Wohnung oder Arbeit),
- das Verkehrsmittel,
- die echte Fahrzeit, auch mit Bus und Bahn.

Was der Agent über die Person lernt, merkt er sich nur mit ihrer Zustimmung. Ein Beispiel ist
„kein Auto“. Bei der nächsten Suche nutzt er dieses Wissen wieder.

Der Service dient zwei Zwecken:

1. **Hauptrepo:** Use Case 3 aus der Gesamtspezifikation (Story 3, Phase 3). Er kommt
   zusätzlich zu den bestehenden Use Cases dazu, mit Outbox, Kafka, Audit, Rate-Limit und
   Krisenfilter.
2. **Sprint-3-Prüfung:** ein isoliertes, minimales Repo. Die Prüferin hat ausdrücklich darum
   gebeten, Prüfungsaufgaben getrennt abzugeben. Es enthält nur, was die zugesagten Funktionen
   (Abschnitt 4) zum Laufen brauchen.

Die Person, der das Projekt gehört, nutzt den Service auf Deutsch. Die Prüfung findet auf
Englisch statt. Deshalb muss beides gleichwertig funktionieren.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**

- **Hauptablauf.** Story 3 läuft vollständig: suchen → Fahrzeiten → wählen → bestätigen →
  idempotent buchen → stornieren.
- **Gedächtnis.**
  - Kurzzeit: Checkpointer pro Gespräch.
  - Langzeit: Profilfakten mit Einwilligung pro Fakt und Historie (Spec 5.4/5.5).
- **Fahrzeiten.** Echte Werte über externe APIs:
  - ÖPNV über Transitous,
  - Auto, Rad und Fuß über OSRM.
- **Sprache.** Deutsch und Englisch. Die Sprache der aktuellen Eingabe hat immer Vorrang.
- **Isoliertes Prüfungsrepo.** Es startet mit einem Befehl und deckt die Tabelle in
  Abschnitt 4 ab.
- **Demo.** `docs/demo_script.md` bekommt einen Abschnitt, mit dem sich alles von Hand
  testen lässt.

**Nicht-Ziele**

- Plugin-System, Agentic RAG, Lernen aus Feedback (bewusst gestrichen, kein Mehrwert für den
  Fall).
- Echtes Login. Die Person wird wie im Hauptrepo per Dropdown gewählt.
- Freie Adresseingabe mit Geocoding. Startorte sind nur Wohn- und Arbeitsadresse aus den
  Stammdaten (Story 3 nennt nur diese beiden).
- Kontext-Speicherung des Gedächtnisses in ChromaDB (Spec 5.4, Schritt J). Story 3 braucht
  keine semantische Gedächtnissuche. Die Fakten liegen strukturiert in der Datenbank.
- Krankenhaus-Navigator (Use Case 4) und MCP-Server.

**Anti-Ziele** (der Service wäre gescheitert, auch wenn er technisch läuft)

- Eine Buchung, Stornierung oder Fakt-Speicherung ohne ausdrückliche Bestätigung.
- Koordinaten gehen an einen externen Dienst, ohne dass die Person zugestimmt hat.
- Erfundene oder geschätzte Fahrzeiten, wenn eine API ausfällt. Dann bricht der Schritt
  kontrolliert ab (Story 3, Fehlerfälle).
- Echte Praxisnamen. Die Praxen sind erfunden, liegen aber an echten Hamburger Straßen.
- Ein Prüfungsrepo mit Kafka, Postgres oder Code, den keine zugesagte Funktion braucht.
- Zwei Codestände derselben Logik, die auseinanderlaufen.

## 3. Randbedingungen

- **Modelle.** Alle Modelle laufen über OpenRouter.
  - Im Hauptrepo nutzt der Use Case die Rolle `PRIVATE_DATA`. Er verarbeitet Adressen und
    Arztkontakte, also gehen keine Cloud-Felder an andere Rollen.
  - Im Prüfungsrepo ist das Modell in den Entwickler-Einstellungen wählbar.
- **Externe Dienste** sind öffentlich und kostenlos, aber ohne Zusagen:
  - **Transitous:** öffentlicher MOTIS-2-Server auf Basis von OSM und GTFS, mit HVV.
    Nutzungsregeln: sprechender User-Agent ohne persönliche Daten, sparsame Abfragen.
  - **OSRM:** FOSSGIS-Server `routing.openstreetmap.de` mit Profilen für Auto, Rad und Fuß.
    Der Demo-Server `router.project-osrm.org` kann nur Auto.
  - Beide Dienste können ausfallen, siehe Abschnitt 6.6.
- **Fiktive Daten.** Alle Daten sind erfunden. Wohn- und Praxisadressen haben feste
  Koordinaten im Seed, deshalb gibt es kein Geocoding.
- **Bekannte Muster im Hauptrepo:**
  - `run_tool_agent`: Tool-Schleife, Korrektur-Runde, Policy-Filter.
  - `PendingAction` mit `prepare_confirmation` / `await_confirmation` / `execute_confirmed`.
  - `POLICIES` pro Use Case, Tool-Register aus `tool_contracts`, `t()`-Texte aus `locales`.
  - Transactional Outbox.
  - Der neue Use Case nutzt genau diese Muster.
- **LangSmith-Tracing** existiert seit PR #12 im Hauptrepo. Das Prüfungsrepo bekommt
  dasselbe Modul.

## 4. Prüfungsumfang (was im Prüfungsrepo laufen muss)

| Aufgabe | Umsetzung im Prüfungsrepo |
|---|---|
| E: LLM-Kritik | Bericht `docs/llm_critique.md`, erzeugt per Skript von einem Modell einer anderen Familie (Bedienbarkeit, Sicherheit, Prompts) |
| E: Persönlichkeit | Tonwahl förmlich / freundlich / knapp im Nutzerbereich, wirkt auf den Systemprompt |
| E: LLM-Auswahl | Modellliste (OpenRouter-IDs) in den Entwickler-Einstellungen |
| E: Temperatur, Max-Tokens | Regler in den Entwickler-Einstellungen |
| E: Hilfe | Hilfe-Seite mit Beispielsätzen DE/EN, Klick übernimmt den Satz in den Chat |
| M: Tokens und Kosten | Anzeige pro Nachricht und pro Gespräch (OpenRouter `usage`) |
| M: Gedächtnis | Kurzzeit über SQLite-Checkpointer, langfristig über `profile_fact` mit Einwilligung und Historie; Seite „Was ich mir merke“ mit Widerruf |
| M: Externe API | Transitous und OSRM |
| M: 5 Tools mit Ein/Aus-Schalter | 7 Tools (Abschnitt 6.3), Schalter in den Entwickler-Einstellungen; ohne Plugin-System |
| M: Bewertungen | Daumen hoch/runter pro Antwort, gespeichert in SQLite, Auswertung in den Entwickler-Einstellungen. Das ist die Feedback-Schleife ohne „Lernen“ |
| M: Multi-Modell | Modelle mehrerer Anbieter über OpenRouter wählbar |
| M: Security Guard | Eingabeprüfung (Länge, Prompt-Injection-Muster), Bestätigungs-Gates, Tools sehen nur die gewählte Person; Entwickler- und Nutzerbereich getrennt |
| H: Observability | LangSmith (EU, Agent-Adresse), optional per Key |
| H: Evaluationsbericht | Tool-Call-Evaluation DE/EN: richtiges Tool, richtige Argumente, Bestätigung eingehalten. Bericht `docs/evaluation_report.md` |
| H: Externe Datenquellen | ÖPNV-Fahrpläne (HVV-GTFS über Transitous) und OSM-Routing reichern die Antwort an |

Login und Personalisierung zählen nicht. Die Person wird per Dropdown gewählt.

Damit sind die Bonusbedingungen klar erfüllt: mindestens 2 Medium- und 1 Hard-Aufgabe.

## 5. Ansätze

**A) Eigenständiges Paket im Hauptrepo, Prüfungsrepo per Export-Skript (gewählt)**

- `packages/appointments` enthält die gesamte Fachlogik und hängt nur von zwei Schnittstellen
  ab: Speicher und Fahrzeit-Client.
- Das Hauptrepo bindet es als Subgraph ein. Das Prüfungsrepo bekommt eine schlanke Hülle.
- `scripts/export_exam.py` kopiert genau das Nötige.
- Vorteile: eine Quelle, Fixes wirken in beiden Repos, das Prüfungsrepo bleibt minimal.
- Kosten: einmal Aufwand für die Schnittstellen und das Skript.

**B) Erst im Prüfungsrepo bauen, dann portieren**

- Vorteil: Am Anfang am schnellsten.
- Nachteil: Danach gibt es zwei Codestände und eine eigene Portierung als Projekt.
- Verworfen, weil es Anti-Ziel „zwei Codestände“ verletzt.

**Verworfen: Prüfungsrepo per Git-Abhängigkeit auf das Hauptrepo**

- Es wäre nicht mehr isoliert, und das Hauptrepo müsste für die Prüferin zugänglich sein.

Die Person hat Ansatz A gewählt, mit Export-Skript.

## 6. Entschiedene Teile des Wie

### 6.1 Aufteilung

```
packages/appointments/          # geteilt, Fachlogik ohne Hauptrepo-Abhängigkeiten
  models.py                     # Pydantic: Practice, Slot, Booking, TravelOption, ProfileFact, …
  ports.py                      # Protocols: AppointmentStore, MemoryStore, TravelProvider
  store_sql.py                  # eine SQLAlchemy-async-Implementierung, läuft auf Postgres und SQLite
  travel.py                     # TransitousClient (ÖPNV), OsrmClient (car/bike/foot), Cache
  service.py                    # Suche, Fahrzeiten, Buchen/Stornieren (idempotent), Gedächtnis
  language.py                   # Sprachwahl (Abschnitt 6.5)
  seed_hamburg.py               # Praxen, Personen, Kontakte, deterministischer Slot-Generator
  locales/de.json, en.json      # feste Texte des Use Cases
apps/appointment_lite/          # die Prüfungs-Hülle; läuft auch im Hauptrepo
  graph.py                      # LangGraph-Agent mit Tools + interrupt-Bestätigung
  app.py                        # Streamlit, eine Datei pro Seite unter views/
  …
scripts/export_exam.py          # kopiert Paket + Hülle + Tests + Doku ins Prüfungsrepo
```

**Regeln für die Aufteilung**

- `packages/appointments` importiert nichts aus dem Hauptrepo, also kein `agent_graphs`,
  `data_access`, `event_contracts` oder `model_gateway`.
- Erlaubt sind nur: Pydantic, SQLAlchemy, httpx und die Standardbibliothek.
- Ein Test im Hauptrepo prüft diese Grenze anhand der Imports.

**Ereignisse**

- Das Paket gibt sie über einen optionalen Callback `on_event(type, payload)` nach außen.
- Im Hauptrepo hängt daran die Outbox. Im Prüfungsrepo landen sie in einem Log bzw. im Trace.

**Export-Skript**

- Aufruf: `uv run python scripts/export_exam.py --target <pfad-zum-pruefungsrepo>`.
- Kopiert werden:
  - `packages/appointments`,
  - `apps/appointment_lite`,
  - die zugehörigen Tests,
  - `exam/README.md`, `exam/pyproject.toml` und `exam/.env.example` aus einer Vorlage im
    Hauptrepo (`exam/`),
  - die beiden Berichte.
- Das Skript schreibt `EXPORTED_FROM` mit dem Commit des Hauptrepos.
- Vorher löscht es im Ziel nur, was ein früherer Export angelegt hat (laut Manifest).
  `135.md` bleibt unangetastet.
- Commit und Push im Prüfungsrepo macht die Person selbst, oder Claude nach Rückfrage.

### 6.2 Daten

**Personen** (neu, fiktiv, IDs `P101`–`P103`, weil `P008`–`P050` schon an generierte Profile vergeben sind; im Prüfungsrepo dieselben drei)

| ID | Wohnort | Arbeit | Auto | Besonderheit |
|---|---|---|---|---|
| P101 | Eimsbüttel | HafenCity | nein, noch nicht im Gedächtnis | lernt „kein Auto“ im Gespräch und speichert es mit Zustimmung |
| P102 | Wandsbek | – | ja | frühere Kontakte zu Hausarzt und Orthopädie; Gedächtnis: bevorzugt vormittags |
| P103 | Altona | Ottensen | nein | Gedächtnis: `preferred_language=en`; schreibt Englisch |

**Praxen**

- 20 erfundene Praxen in 6 Fachgebieten: Allgemeinmedizin, Orthopädie, Dermatologie, HNO,
  Augenheilkunde, Gynäkologie.
- **Allgemeinmedizin: 10 Praxen.** Hausarztpraxen sind in der Realität viel häufiger als
  Facharztpraxen.
  - Sie verteilen sich über die Bezirke: mindestens je eine in Eimsbüttel, HafenCity/Mitte,
    Wandsbek und Altona/Ottensen, die übrigen in weiteren Stadtteilen (z. B. Barmbek,
    Winterhude, Eppendorf, St. Georg, Harburg, Bergedorf).
  - So findet jede Demo-Person mehrere Hausarztpraxen in unterschiedlicher Entfernung.
  - Mindestens zwei davon sprechen Englisch (für P103).
- **Die anderen fünf Fachgebiete: je 2 Praxen** in unterschiedlichen Bezirken, damit sich die
  Fahrzeiten sichtbar unterscheiden.
- `search_practices` liefert weiter höchstens 5 Praxen an `calculate_travel_options`
  (Abschnitt 6.6). Bei Allgemeinmedizin wählt es vorher aus:
  - bekannte Praxen zuerst,
  - danach die nach Luftlinie nächsten zum Startort.
  - Die Luftlinie wird lokal gerechnet, ohne externen Aufruf.
- Jede Praxis hat:
  - einen erfundenen Namen,
  - eine echte Straße nahe einer echten Haltestelle,
  - feste Koordinaten,
  - Sprachen (z. B. `de`, `en`),
  - Barrierefreiheit (ja/nein).

**Frühere Kontakte**

- Sie stehen in einer eigenen Tabelle `practice_contact` (person, practice, last_visit).
- Im Hauptrepo werden sie zusätzlich aus `treatment` abgeleitet, wo der Anbieter einer Praxis
  entspricht. Dafür bekommen P102s Behandlungen die Namen der Seed-Praxen.

**Termine**

- Ein deterministischer Generator erzeugt sie, abhängig von Praxis-ID und Datum.
- Zeitraum: die nächsten 14 Tage ab `today`, Mo–Fr 08–18 Uhr, je Praxis 4–10 Slots pro Tag.
- Gebuchte Slots stehen in `appointment_booking`. Frei ist ein Slot, wenn es für ihn keine
  aktive Buchung gibt.

**Gedächtnis**

- Tabelle `profile_fact` mit den Spalten: `id`, `person_id`, `key`, `value`, `source`
  (`master_data` | `conversation`), `consented_at`, `conversation_id`, `valid_from`,
  `valid_to`.
- Erlaubte Schlüssel (Whitelist): `has_car`, `preferred_mode`, `preferred_start`,
  `preferred_time_of_day`, `max_travel_minutes`, `preferred_language`, `needs_accessibility`,
  `preferred_contact_time` (für die Pflege-Beratung, Abschnitt 9).
- Ein neuer Wert beendet den alten (`valid_to`). Die Historie bleibt erhalten.
- Ein Widerruf setzt `valid_to`, ohne einen neuen Wert anzulegen.

**Buchungen**

- Tabelle `appointment_booking` mit den Spalten: `id`, `person_id`, `slot_id`,
  `practice_id`, `start`, `status` (`booked` | `cancelled`), `idempotency_key` (unique),
  `created_at`, `cancelled_at`.
- Ein Partial-Unique-Index auf `slot_id where status='booked'` verhindert Doppelbuchungen.
  Er funktioniert in Postgres und SQLite.

**Hauptrepo**

- Migration `0006_appointments.py` legt die Tabellen an.
- `migrate_and_seed` und `reset_demo` befüllen sie.

**Prüfungsrepo**

- `create_all` und Seed beim ersten Start in `data/app.db`.

### 6.3 Tools

| Tool | Zweck | Bestätigung |
|---|---|---|
| `get_profile_context` | Stammdaten-Auszug (Startorte, Auto) + gültige Profilfakten + frühere Kontakte | – |
| `search_practices` | Praxen nach Fachgebiet, optional Sprache/Barrierefreiheit; markiert bekannte Praxen | – |
| `calculate_travel_options` | Fahrzeit vom Startort (home/work) zu bis zu 5 Praxen je Verkehrsmittel | **externe Datenübertragung**, einmal pro Gespräch und Startort |
| `search_appointments` | freie Slots je Praxis im Zeitfenster, optional Tageszeit | – |
| `book_appointment` | bucht einen Slot idempotent | **Buchung** |
| `cancel_appointment` | storniert eine eigene Buchung | **Stornierung** |
| `save_profile_fact` | speichert/ändert/widerruft einen Fakt | **Speicherung**, je Fakt |

Die Namen weichen bewusst von Spec 4.4 ab, und zwar so:

- `get_previous_physicians` geht in `get_profile_context` auf.
- `search_physicians` heißt jetzt `search_practices`.
- `propose_profile_fact` braucht kein eigenes Tool. Die Bestätigung ist der Vorschlag.

Die Tools nehmen nie eine Personen-ID vom Modell entgegen. Die Person kommt aus dem
Laufzeitkontext.

Es gibt die vier getrennten Bestätigungen aus Story 3:

- Speicherung,
- externe Übertragung,
- Buchung,
- Stornierung (aus Spec 2.3).

**Was die Buchungsbestätigung zeigt** (Story 3, Schritt 10):

- Praxis,
- Zeitpunkt,
- Startort,
- Verkehrsmittel und Fahrzeit,
- welche Daten an die Praxis gehen (Name, Versichertennummer: simuliert).

**Idempotenz**

- Der Idempotenzschlüssel ist die `confirmation_id` der Bestätigung.
- Kommt dieselbe Bestätigung erneut an, liefert das Tool die bestehende Buchung zurück.
- Ist der Slot inzwischen vergeben, liefert das Tool `slot_taken`. Der Agent bietet dann die
  nächsten freien Slots an.

### 6.4 Agent und Graph

**Hauptrepo**

- Neuer Use Case `APPOINTMENT_BOOKING` mit eigenem Intent.
- `ROUTE_PROMPT` wird erweitert. Der Intent `later_phase` gilt für Terminbuchung nicht mehr.
- Subgraph `appointment_booking` nutzt `run_tool_agent` mit Policy:
  - Rollen nur `PRIVATE_DATA`,
  - die 7 Tools,
  - `confirmation_tools` = book, cancel, save_profile_fact,
  - plus `calculate_travel_options`, solange keine Übertragungs-Zustimmung im State steht.
- Bestätigungen laufen über die bestehenden Knoten `prepare_confirmation` /
  `await_confirmation` / `execute_confirmed`.
- Die Erfolgstexte kommen in `_SUCCESS_TEXT`.
- Nach einer bestätigten Übertragung setzt der Graph im State
  `appointment.travel_consent[start]=true` und führt das Tool aus. Gilt nur für dieses
  Gespräch.
- Die Ereignisse sind die aus Story 3 und gehen über die Outbox:
  - `intent.appointment.detected`
  - `profile.context.loaded`
  - `profile.fact.confirmation.requested`
  - `appointment.search.requested` / `.completed`
  - `action.confirmation.requested`
  - `appointment.booked` / `appointment.cancelled`
  - `profile.fact.saved`
- Die Payloads enthalten nur IDs und Codes, keine Adressen (Spec 6.4).
- In der UI werden Tool-Ergebnisse als Karten gezeigt (Praxis, Fahrzeiten je Verkehrsmittel,
  Slots) und laufen über die bestehenden `tool_results`-Views.

**Prüfungsrepo**

- Ein LangGraph-Agent: Modellknoten mit gebundenen Tools ↔ Tool-Knoten.
- Vor bestätigungspflichtigen Tools hält der Graph mit `interrupt()` an. Die UI zeigt die
  Zusammenfassung mit den Knöpfen „Bestätigen“ und „Ablehnen“. Danach geht es mit
  `Command(resume=…)` weiter.
- Ausgeschaltete Tools werden gar nicht erst an das Modell gebunden.
- Checkpointer: `SqliteSaver` mit `thread_id` pro Gespräch.

**Zur Begründung von Function Calling statt festem Ablauf**

- Story 3 hat einen variablen Ablauf. Rückfragen, Fakt-Speicherung und Startort-Frage fallen
  je nach Person an.
- Die Prüfungskriterien verlangen erklärbares Function Calling.
- Die Bestätigungs-Gates sitzen deterministisch im Graph, nicht im Prompt.

### 6.5 Sprache

Die Antwortsprache wird pro Nachricht bestimmt, in dieser Reihenfolge:

1. Sprache der aktuellen Eingabe. Sie ist dominant, egal was gespeichert ist.
2. Ist sie nicht eindeutig (z. B. „ok“, „10:30“): die Sprache der letzten eindeutigen
   Eingabe im Gespräch.
3. Sonst der Profilfakt `preferred_language`.
4. Sonst Deutsch (Stammdaten-Standard).

**Wie die Sprache erkannt wird**

- Die Erkennung läuft deterministisch mit einer kleinen Bibliothek, z. B. `lingua-py` auf
  de/en beschränkt, mit einer Mindestlänge und einem Konfidenz-Schwellwert. So kostet sie
  keinen Modellaufruf.
- Antwortet jemand konsequent auf Englisch, obwohl kein Fakt gespeichert ist, schlägt der
  Agent höchstens einmal pro Gespräch vor, `preferred_language` zu speichern. Auch dafür
  braucht es die Zustimmung.

**Was die Sprache wo bestimmt**

- **Feste Texte** (Bestätigungen, Fehler, Hinweise) kommen aus `de.json` / `en.json`. Sie
  sind geprüfte Vorlagen und nicht frei generiert.
- **Systemprompt:** bleibt Englisch. Er bekommt die Anweisung, in der bestimmten Sprache zu
  antworten.
- **Daten** wie Straßen und Fachgebietsnamen bleiben deutsch. Fachgebiete bekommen ein
  englisches Label in der Locale.
- **UI-Labels:** Im Prüfungsrepo stellt ein Sprachschalter in der Seitenleiste nur die Labels
  um, Standard Englisch. Im Hauptrepo bleiben sie Deutsch.
- **Hauptrepo:** `t()` bekommt einen optionalen Parameter `locale`. Ohne ihn bleibt alles
  wie bisher.

### 6.6 Fahrzeiten

**Ablauf einer Berechnung**

- Startort: `home` oder `work` aus den Stammdaten. Fehlt die Angabe und es gibt beides,
  fragt der Agent nach (Akzeptanzkriterium).
- **ÖPNV:** Transitous `GET /api/v1/plan` von Startort zu Praxis, Abfahrt am Termintag
  30 Minuten vor dem Slot. Ohne gewählten Slot gilt der nächste Werktag 9:00. Ergebnis:
  schnellste Verbindung mit Dauer, Umstiegen und Linien.
- **Auto/Rad/Fuß:** OSRM `route/v1/{profile}` am FOSSGIS-Server. Ergebnis: Dauer und
  Distanz.
- **Welche Verkehrsmittel:**
  - Ohne Auto (Stammdaten oder Fakt) wird kein Auto gerechnet.
  - Ist `preferred_mode` gesetzt, wird das zuerst gezeigt.

**Datensparsamkeit und Etikette**

- Die Koordinaten werden auf 3 Nachkommastellen gerundet, also etwa 100 m.
- Es gibt keine Namen und keine Adresstexte nach außen.
- User-Agent `krankenkassen-prototyp/1.0 (training project)`.
- Cache: 1 Stunde pro (Start, Ziel, Modus, Stunde).
- Höchstens 5 Praxen pro Anfrage.

**Fehlerfälle**

- Timeout (10 s), HTTP-Fehler oder keine Route: Das Verkehrsmittel wird als „nicht
  berechenbar“ markiert.
- Fallen alle Verkehrsmittel aus, bricht der Schritt ab. Der Agent bietet einen späteren
  Versuch an oder eine Suche ohne Fahrzeit, ausdrücklich so gekennzeichnet.
- Es gibt nie einen Schätzwert.

**Tests**

- Die Tests laufen gegen aufgezeichnete Antworten (respx). Ein manueller Smoke-Test
  `make travel-smoke` fragt die echten Dienste ab.

### 6.7 Prüfungs-Hülle (Streamlit)

- **Seitenleiste, Nutzerbereich:**
  - Person (Dropdown),
  - Ton (förmlich/freundlich/knapp),
  - UI-Sprache,
  - Hilfe,
  - „Was ich mir merke“ mit Widerruf,
  - „Meine Termine“ mit Storno-Knopf. Auch dieser Weg geht über die Bestätigung.
- **Entwickler-Einstellungen** (eigene Seite, getrennt vom Nutzerbereich):
  - Modell,
  - Temperatur,
  - Max-Tokens,
  - Tool-Schalter,
  - Bewertungsauswertung,
  - Kosten gesamt,
  - Tracing-Status.
- **Chat:** Antwort, Tool-Karten, Bestätigungsdialog, Kosten pro Nachricht,
  Daumen hoch/runter.
- **Start:** `uv sync && uv run streamlit run apps/appointment_lite/app.py`. Nötig ist nur ein
  `OPENROUTER_API_KEY` in `.env`, LangSmith ist optional.

### 6.8 Tests und Nachweise

- **Unit:**
  - Slot-Generator deterministisch,
  - Idempotenz und Doppelbuchung,
  - Fakt-Historie und Widerruf,
  - Sprachwahl (inklusive „Eingabe schlägt Gedächtnis“),
  - Rundung der Koordinaten,
  - Import-Grenze des Pakets.
- **Contract:** Transitous- und OSRM-Parser gegen aufgezeichnete Antworten.
- **Graph (Fake-Modell):**
  - keine Buchung ohne Bestätigung,
  - Übertragungs-Zustimmung vor der Fahrzeit,
  - Startort-Rückfrage,
  - `slot_taken`-Pfad,
  - Ausfall aller Fahrzeit-Dienste.
- **Eval:** `tests/appointment_eval/` mit etwa 20 Fällen, je zur Hälfte DE/EN. Gemessen werden
  Tool-Auswahl, Argumente, Bestätigung eingehalten und Antwortsprache. Läuft mit
  `make appointment-eval` und schreibt `docs/evaluation_report.md` (Kosten unter 1 USD).
- **LLM-Kritik:** `scripts/llm_critique.py` schreibt `docs/llm_critique.md`.
- **Demo:** neuer Abschnitt in `docs/demo_script.md` mit drei Abläufen:
  - P101 lernt „kein Auto“ und bucht per ÖPNV.
  - P102 nutzt einen bekannten Orthopäden mit dem Auto und storniert danach.
  - P103 auf Englisch. Dazu: eine Zeile auf Deutsch, und die Antwort kommt auf Deutsch.
  - Für beide Oberflächen: Hauptrepo und Prüfungs-Hülle.

## 7. Dem Builder überlassen

- Konkrete Praxisnamen, Straßen und Koordinaten, im Rahmen von Abschnitt 6.2.
- Prompt-Wortlaut und Ton-Varianten.
- Layout der Tool-Karten und Seiten.
- Wahl der Sprach-Erkennungsbibliothek, wenn sie die Regeln aus 6.5 erfüllt.
- Aufteilung in PRs im Hauptrepo. Vorschlag: Paket + Seed → Hauptrepo-Use-Case → Hülle +
  Export → Eval und Doku.

## 8. Entscheidungen nach dem Builder-Check (Claudes Calls, bitte prüfen)

Diese Punkte haben sich bei der Gegenlese ergeben. Sie gehen den Abschnitten oben vor.

1. **Startorte und Koordinaten.**
   - Das Paket besitzt eine eigene Tabelle `person_location`:
     - Spalten: `person_id`, `kind` (`home` | `work`), `label`, `lat`, `lon`,
       `address_ref`, `valid_from`.
     - `address_ref` ist die Adress-ID im Hauptrepo, im Prüfungsrepo `null`.
   - Personendaten (Name, Auto, Versichertennummer) liest das Paket über einen Port
     `PersonDirectory`. Hier gibt es bewusst zwei Adapter:
     - im Hauptrepo über `insured_person` und `address`,
     - im Prüfungsrepo über eine kleine Tabelle `person` aus `seed_hamburg.py`.
   - Alles andere läuft über die eine `store_sql.py`.
   - P101–P103 kommen im Hauptrepo in `infra/seed/dataset.py`, als feste Demo-Profile, angehängt nach den
     generierten Profilen, damit die RNG-Folge gleich bleibt. Ihre Koordinaten kommen aus
     `seed_hamburg.py`.
   - **Adresse geändert (UC 7):** Ist die aktuelle Adresse jünger als `person_location` oder
     stimmt `address_ref` nicht überein, gilt der Startort als unbekannt.
     `calculate_travel_options` liefert dann `location_unknown`. Der Agent sagt, dass er für
     die neue Adresse keine Fahrzeit berechnen kann, und bietet den anderen Startort an.
     Kein Geocoding.
2. **Nach einer bestätigten Aktion zurück zum Modell (Hauptrepo).**
   - Die Erweiterung ist additiv, für die anderen Use Cases bleibt alles gleich.
   - `PendingAction.data["return_to"]="appointment_booking"` nutzt den bestehenden
     `after_execute`-Mechanismus. Er bringt das Tool-Ergebnis zurück in den Subgraph, und der
     Agent formuliert die Antwort: Fahrzeiten zeigen, bei `slot_taken` Alternativen anbieten.
   - `run_tool_agent` bekommt optionale Parameter:
     - `extra_confirmation: frozenset[str]` für die Übertragungs-Zustimmung aus dem State,
     - `summary_builder` für die Buchungszusammenfassung mit Praxis, Zeit, Startort,
       Verkehrsmittel, Fahrzeit und Datenweitergabe.
   - Ohne diese Parameter bleibt das Verhalten unverändert.
3. **`has_car`: Stammdaten gegen Fakt.**
   - Ein gültiger Profilfakt geht den Stammdaten vor, weil er neuer ist und von der Person
     selbst stammt. Ohne Fakt gilt `insured_person.has_car`.
   - P101 hat in den Stammdaten `has_car=True`, das Auto ist aber verkauft. Im Gespräch sagt
     P101 „Ich habe kein Auto mehr“, und der Agent bietet an, das zu speichern.
   - Die Stammdaten selbst ändert der Agent nicht.
4. **Gedächtnis-Schema.**
   - Es folgt der Gesamtspezifikation und dem Phase-2-Plan: `profile_fact` und
     `profile_fact_consent`, mit Partial-Unique-Index auf `(person_id, key)` für
     `valid_to IS NULL` und `idempotency_key`.
   - Die Einwilligung hat damit eine eigene Zeile, statt `consented_at` in `profile_fact`.
   - Migration `0006_appointments_profile_facts.py`.
   - Fakt-Schlüssel nach 6.2; `mobility` aus dem Phase-2-Plan wird `has_car` plus
     `preferred_mode`.
   - Siehe offene Frage 1.
5. **Spracherkennung.** `lingua-language-detector` kommt auf die Positivliste des Pakets und
   in das pyproject des Prüfungsrepos. Der Import-Test erlaubt ihn ausdrücklich.
6. **Ein Satz Tool-Definitionen.**
   - Für jedes Tool liegen im Paket einmalig (`tools.py`, ohne LangChain):
     - Name und Beschreibung,
     - das Pydantic-Argumentmodell,
     - der Bestätigungstyp.
   - Die Systemprompt-Bausteine liegen in `prompts.py`.
   - Beide Seiten erzeugen daraus ihre Bindung:
     - das Hauptrepo `tool_contracts`-Specs,
     - die Hülle LangChain-`StructuredTool`.
   - Der Ablauf selbst ist zweimal gebaut. Das ist gewollt: Das Hauptrepo nutzt
     `run_tool_agent` mit Outbox, die Hülle einen eigenen kleinen Graphen mit `interrupt()`.
     Die Eval läuft gegen die Hülle, die Graph-Tests gegen beide.
   - **„Läuft auch im Hauptrepo“** heißt: Die Hülle startet dort eigenständig mit SQLite, ohne
     Postgres und Outbox, genau wie im Prüfungsrepo. Die Hauptrepo-UI bekommt den Use Case
     über den Hauptgraphen.

## 9. Entscheidung der Person: Pflege-Beratung speichert auch Fakten (Variante b)

Die Pflege-Beratung (Use Case 6) bekommt im Hauptrepo ebenfalls die Fakt-Speicherung.
Damit ersetzt dieses Design den Profilfakten-Teil des Phase-2-Plans
(`2026-12-01-phase2-kafka-datenaenderung.md`, Task „Profilfakten“). Übernommen und angepasst
wird Folgendes:

- **Gemeinsamer Speicher.** Beide Use Cases nutzen dieselben Tabellen und denselben
  `MemoryStore` aus `packages/appointments`. Das Hauptrepo darf das Paket importieren,
  umgekehrt nicht. Ebenso gemeinsam ist das Tool `save_profile_fact` mit seiner
  Bestätigung.
- **Erkennung im Pflege-Gespräch.**
  - Sie läuft deterministisch wie im Phase-2-Plan: `detect_fact` in `care_collect`, ohne
    Modell und ohne Cloud. Die Cloud-Felder der Pflege-Policy bleiben unverändert.
  - Erkannt werden `has_car` und neu `preferred_contact_time` (`morning` | `afternoon`).
    `preferred_contact_time` kommt dafür auf die Whitelist aus 6.2.
- **Angebot.**
  - Erst nach der Pflegeantwort bietet `care_offer` die Speicherung an, und nur, wenn der
    Wert neu ist oder sich geändert hat.
  - Ein bekannter Wert wird nicht angeboten.
  - Das Rückrufangebot bleibt eigenständig, die Bestätigung ist getrennt.
- **Weitergabe zwischen den Use Cases.** Ein im Pflege-Gespräch gespeichertes „kein Auto“
  nutzt die Terminbuchung danach. Das wird ein eigener Demo-Schritt:
  1. P101 erwähnt es zuerst in der Pflege-Beratung.
  2. P101 bucht danach einen Termin, und der Agent rechnet ohne Auto.
- **Ereignis `profile.fact.saved`.** Es gilt für beide Use Cases und führt im Audit bis zur
  Kundeneingabe zurück.
- **Tests.** Die Graph-Tests aus dem Phase-2-Plan werden übernommen:
  - Fakt erst nach der Bestätigung gespeichert,
  - bekannter Fakt nicht angeboten.
  - Dazu kommt ein Test über die Use-Case-Grenze: in der Pflege gespeichert, in der
    Terminbuchung genutzt.
- **Prüfungsrepo.** Die Pflege-Integration betrifft nur das Hauptrepo und kommt nicht ins
  Prüfungsrepo.
