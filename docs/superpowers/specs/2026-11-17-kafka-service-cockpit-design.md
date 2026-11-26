# Design: Kafka mit Mehrwert – lesbare Events, Service-Cockpit, Vortrag und Demo

**Datum:** 17. November 2026
**Branch:** `kafka-service-cockpit` (von `phase1`)
**Status:** Entwurf zur Freigabe

## 1. Absicht

Kafka ist im Projekt eingebaut, aber niemand liest die Events: Es gibt keinen einzigen
Consumer, gelesen wird nur von Hand in Kafbat UI, und die Events sind dort schwer zu deuten.
Damit bleibt offen, warum das Projekt überhaupt Kafka nutzt.

Dieses Vorhaben schafft einen sichtbaren Mehrwert: Ein **Service-Cockpit** für Angestellte der
fiktiven Krankenkasse liest die Events als eigener, unabhängiger Dienst und macht daraus eine
Arbeitsliste. Die Events werden für Menschen lesbar. Ein **Vortrag (PDF)** erklärt Kafka erst
allgemein und dann in diesem Projekt, ein **Demo-Skript** führt den Mehrwert live vor.

Publikum ist der Kurs. Die Datei `125.md` (Kursaufgaben) spielt keine Rolle.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**
1. Jedes Event trägt einen deutschen Klartext (`summary`) ohne Personendaten und Kafka-Header,
   nach denen man in Kafbat UI filtern kann.
2. Ein Dienst `service-worker` liest alle Topics als Consumer-Group `service-cockpit` und
   pflegt daraus eine Arbeitsliste und ein Ereignisprotokoll in Postgres.
3. Ein Dienst `service-cockpit` (Streamlit, Port 8502) zeigt dem Service-Team offene Rückrufe
   mit Details, Sicherheits-Hinweise, Widerspruchs-Entwürfe und ein Live-Lagebild.
4. Ein getesteter Happy Path, der genau so vorgeführt werden kann (§ 9).
5. Vortrag als PDF und Demo-Skript in `docs/kafka/`.

**Nicht-Ziele**
- Keine Rückmeldung vom Cockpit über Kafka an die Chat-App (z. B. „Rückruf erledigt“ als
  Event). „Erledigt“ wird nur in der Cockpit-Tabelle gespeichert.
- Keine Anmeldung oder Rollen im Cockpit. Es ist ein Demo-Werkzeug im lokalen Netz.
- Keine Mehr-Broker-Konfiguration, keine weiteren Partitionen, keine Schema-Registry.
- `dead-letter-events` bleibt ungenutzt; der Vortrag nennt das offen.

**Anti-Ziele**
- Personendaten (Name, Telefonnummer, Versichertennummer, Nachrichtentexte) landen in Kafka,
  auch nicht im neuen `summary`.
- Das Cockpit liest Daten der Chat-App an Kafka vorbei, also ohne dass ein Event es ausgelöst
  hat. Ausnahmen sind genau zwei Nachschlagevorgänge, beide ausgelöst durch ein Event:
  Rückruf-Details über die `callback_id` und Name/Telefon der Person bei einem Krisenhinweis
  (§ 7).
- Die Demo hängt an Glück: Der vorgeführte Weg ist nicht durch einen Test abgesichert.
- Die Chat-App wird langsamer oder fällt aus, wenn Worker oder Cockpit nicht laufen.

## 3. Ausgangslage (Stand `phase1`, 17.11.2026)

- Broker `apache/kafka:3.9.1` (KRaft, ein Knoten), Kafbat UI auf Port 8080.
- Sechs Topics mit je 1 Partition, Replikationsfaktor 1 (`infra/seed/create_topics.py`).
- `KafkaEventPublisher` (`packages/event_contracts/publishers.py`) sendet `EventEnvelope` als
  JSON, Schlüssel ist die `conversation_id`. Keine Header.
- `emit()` (`packages/event_contracts/emit.py`) erzeugt Events über `EventContext.new_event`.
- `callback.requested` enthält nur `callback_id`, `contact_point_id`, `preferred_time`; Thema,
  Name und Telefon stehen in `callback_request` in Postgres.
- `make reset-demo` leert alle Tabellen aus `Base.metadata` und legt die Topics neu an.

## 4. Lösungswege

| Weg | Inhalt | Abwägung |
|---|---|---|
| **1** | **Eigener Worker (Consumer-Group) schreibt eine Arbeitsliste in Postgres; eigenes Cockpit liest sie** | **Gewählt.** Realistisch (Lesemodell), „Erledigt“ bleibt erhalten, Rückstand (Lag) der Consumer-Group ist in Kafbat UI sichtbar und macht das Nachholen vorführbar. Kosten: zwei Container, eine Migration. |
| 2 | Cockpit liest Kafka selbst, Liste im Speicher, beim Start von vorn | Einfacher; aber Erledigt-Status geht verloren und es gibt keinen sichtbaren Lag. |
| 3 | Cockpit als Seite in der Chat-App | Wenig Aufwand, widerspricht aber der Botschaft „unabhängiger Dienst“. |

## 5. Lesbare Events

**`summary`:** neues optionales Feld `summary: str | None = None` in `EventEnvelope`
(`event_version` bleibt 1, das Feld ist additiv). Gesetzt wird es zentral in `emit()` über eine
neue Funktion `describe(event_type: str, payload: dict) -> str` in
`packages/event_contracts/summaries.py`.
- Pro Event-Typ aus `EVENT_TOPICS` ein deutscher Satz, z. B.
  `callback.requested` → „Rückruf angefragt · Anlaufstelle {contact_point_id} · Wunschzeit
  {preferred_time}“, `security.crisis.detected` → „Krisenhinweis erkannt ({source})“,
  `intent.care_guidance.detected` → „Anliegen erkannt: Pflegeberatung“.
- Platzhalter nur aus einer **Positivliste** von Payload-Feldern, die keine Personendaten sind
  (IDs von Dokumenten/Rückrufen/Anlaufstellen, Zähler, Statuswerte, Quellen, Tool-Namen,
  Modellrollen). Unbekannte Typen bekommen einen Standardtext aus dem Typnamen.
- Ein Test prüft: Jeder Typ in `EVENT_TOPICS` hat einen eigenen Text, und kein Text enthält ein
  Feld außerhalb der Positivliste.

**Kafka-Header:** `KafkaEventPublisher.publish` sendet zusätzlich die Header `event_type`,
`use_case`, `actor_type`, `data_classification` (UTF-8, leere Werte weglassen).

## 6. Service-Worker

- Neues Paket `apps/service_worker/` mit Einstieg `python -m service_worker`.
- `aiokafka.AIOKafkaConsumer` auf alle Topics aus `Topic`, `group_id="service-cockpit"`,
  `auto_offset_reset="earliest"`, `enable_auto_commit=False`.
- Pro Event: in **einer** Transaktion Eintrag ins Protokoll und ggf. in die Arbeitsliste, danach
  Offset-Commit. Zustellung „mindestens einmal“, Schreibvorgänge idempotent über `event_id`.
- Ungültige Nachrichten (kein gültiges `EventEnvelope`) werden mit Warnung im Log übersprungen
  und committet, damit der Worker nicht hängen bleibt.
- Schreibt ein strukturiertes Log pro verarbeitetem Event (`event_type`, `topic`, `offset`).

**Neue Tabellen** (Migration `0002`, Modelle in `data_access.models`, damit `reset-demo` sie
mit leert):

| Tabelle | Spalten |
|---|---|
| `service_event_log` | `event_id` (PK), `occurred_at`, `event_type`, `topic`, `summary`, `conversation_id`, `use_case`, `actor_type` |
| `service_inbox` | `event_id` (PK), `kind` (`callback` / `security` / `objection`), `occurred_at`, `title`, `conversation_id`, `insured_person_id`, `ref_id`, `status` (`open` / `done`), `done_at` |

**Was in die Arbeitsliste kommt:**

| Event | `kind` | `ref_id` |
|---|---|---|
| `callback.requested` | `callback` | `payload.callback_id` |
| `security.crisis.detected`, `security.injection.detected`, `security.foreign_profile.denied` | `security` | – |
| `document.saved` mit `payload.kind == "objection_draft"` | `objection` | `payload.document_id` |

`title` ist der `summary` des Events. *(Entscheidung nach Builder-Check:)*
`objection.draft.created` wird nicht genutzt, weil es keine Dokument-ID trägt und vor der
Bestätigung entsteht. `document.saved` kommt erst nach der Bestätigung, so erscheinen im
Cockpit nur gespeicherte Entwürfe.

## 7. Service-Cockpit

- Neues Paket `apps/service_cockpit/` (Streamlit), eigener Container auf Port 8502. Gleiches
  Theme wie die Chat-App (`.streamlit/config.toml`, Blau/Weiß).
- Liest nur `service_inbox`, `service_event_log` und zwei Nachschlagevorgänge:
  - **Rückruf:** über `ref_id` die Details aus `callback_request`, `insured_person` und
    `contact_point`: Name, Telefonnummer, Thema, Wunschzeit, Anlaufstelle, Zeitpunkt.
    `callback.requested` wird kurz *vor* dem Datenbank-Commit veröffentlicht. Solange der
    Datensatz noch nicht sichtbar ist, zeigt die Karte „Details werden geladen …“ und füllt
    sich beim nächsten Aktualisieren. Wird der Datensatz nie sichtbar (Commit gescheitert),
    bleibt die Karte so stehen und kann auf „Erledigt“ gesetzt werden.
  - **Krisenhinweis** (`security.crisis.detected`): Name und Telefonnummer der Person über
    `insured_person_id` aus `insured_person`, damit jemand helfen kann.
  - **Injection-Versuch und Zugriff auf fremde Daten** bleiben anonym: nur Zeitpunkt, Klartext
    und Gesprächs-ID.
- **Aufbau:**
  1. Kopf: „Service-Cockpit“, Kennzahlen offene Rückrufe / Sicherheits-Hinweise / Entwürfe.
  2. **Offene Rückrufe** als Karten mit Details und Knopf „Erledigt“ (setzt `status=done`,
     `done_at`). Erledigte Rückrufe einklappbar darunter.
  3. **Sicherheits-Hinweise** und **Widerspruchs-Entwürfe** als Listen.
  4. **Live-Lagebild:** die letzten 30 Einträge aus `service_event_log` mit Zeit, Topic,
     Klartext.
  5. **Technik-Box** (dunkelgrau wie in der Chat-App): Consumer-Group, letzter verarbeiteter
     Zeitpunkt, Anzahl Protokolleinträge.
- Aktualisierung alle 3 Sekunden (`st.fragment(run_every=3)`).

## 8. Betrieb

- `docker-compose.yml`: Dienste `service-worker` (abhängig von `kafka`, `postgres`, erfolgreicher
  `migration`) und `service-cockpit` (Port 8502, abhängig von `postgres`), Image `kk-app:local`.
- Fällt der Worker aus, läuft die Chat-App unverändert weiter (Anti-Ziel).
- `make reset-demo` *(Entscheidung nach Builder-Check)*: stoppt zuerst den Dienst
  `service-worker` (`docker compose stop`), leert dann wie bisher alle Tabellen (die neuen
  automatisch über `Base.metadata`), legt die Topics neu an, löscht die Consumer-Group
  `service-cockpit` und startet den Worker wieder. Der Worker muss das Neuanlegen der Topics
  also nicht im laufenden Betrieb überstehen.
- README und `docs/architecture.md` bekommen die zwei neuen Dienste und Port 8502.

## 9. Happy Path und Tests

**Der Demo-Weg (vorgeführt und getestet):**
1. Pflegefrage stellen, Rückruf anbieten lassen, „Bestätigen“ klicken (Chat-App, Profil Erika
   Muster).
2. Im Cockpit erscheint innerhalb weniger Sekunden der Rückruf mit Name, Telefon, Thema,
   Anlaufstelle.
3. In Kafbat UI ist das Event `callback.requested` mit Klartext und Headern lesbar.
4. Worker stoppen, eine weitere Frage stellen: Kafbat UI zeigt Lag > 0 für `service-cockpit`.
   Worker starten: Lag geht auf 0, das Lagebild zeigt die verpassten Events.
5. Rückruf im Cockpit auf „Erledigt“ setzen.

**Tests:**
- Unit: `describe()` für alle Typen und Positivliste; Header im Publisher; Worker-Logik
  (Event → Protokoll/Arbeitsliste, idempotent bei doppelter Zustellung, ungültige Nachricht
  übersprungen); Cockpit mit `AppTest` und Fake-Repository (Rückruf-Karte, Erledigt-Knopf).
- Integration (`-m integration`, echtes Kafka und Postgres, **kein Modell**):
  `test_service_cockpit_happy_path` – Rückruf in Postgres anlegen, `callback.requested` über
  den echten Publisher senden, Worker-Durchlauf, Arbeitsliste enthält den Rückruf mit Details;
  zweiter Teil: Events senden während der Worker steht, danach starten, alle kommen an.
  *(Entscheidung nach Builder-Check:)* Der Test nutzt eine eigene Consumer-Group
  (`service-cockpit-test-<zufall>`) und eigene IDs, stört damit den laufenden
  `service-worker` nicht und löscht am Ende alle Zeilen, die er angelegt hat.
- Unit: Karte „Details werden geladen …“, solange der Rückruf-Datensatz fehlt; Krisenhinweis
  mit Name/Telefon, Injection-Hinweis ohne.
- E2E (`-m e2e`, braucht OpenRouter-Key): kompletter Weg 1–2 über die echte API.
- Neues Make-Ziel `make demo-check`: führt den Integrations-Happy-Path aus. Vor jeder Demo
  ausführen, und zwar **vor** `make reset-demo`, damit die Demo leer startet.

## 10. Vortrag und Demo-Skript

- **Entstehung *(entschieden)*:** Die Folien werden als Slides-Artefakt auf claude.ai gebaut,
  nachdem Worker und Cockpit fertig sind, damit sie den echten Stand zeigen. Die Person lädt
  das PDF dort herunter und legt es als `docs/kafka/kafka_vortrag.pdf` ab. Der Link zum
  Artefakt steht in `docs/kafka/README.md`. Sprache Deutsch, Farben Blau/Weiß passend zur App.
- **Teil 1 – Kafka allgemein (3 Folien):** (1) Was Kafka ist: verteiltes, dauerhaftes Log mit
  Topics, Partitionen, Offsets; Producer und Consumer. (2) Wozu man es nutzt: Entkopplung,
  mehrere unabhängige Leser, Nachholen und Wiederabspielen, Audit-Trail, Lastspitzen puffern.
  (3) Warum das sinnvoll ist und wann nicht (Gegenüberstellung zu direktem API-Aufruf und
  Datenbank-Tabelle).
- **Teil 2 – Kafka in diesem Projekt:** Architektur-Bild (Chat-App → Kafka → Worker → Cockpit,
  Kafbat UI), die sechs Topics, ein Event mit Klartext und Headern, die Kausalkette
  (`correlation_id`/`causation_id`), „Erst Kafka, dann Datenbank“, Personendaten bleiben
  draußen (Event meldet, Datenbank liefert die Akte), das Cockpit mit Consumer-Group und Lag,
  was noch fehlt (Dead-Letter, eine Partition, kein Rückkanal).
- `docs/kafka/demo_kafka.md` im Stil von `docs/demo_script.md`: Vorbereitung (`make up`,
  `make demo-check`, `make reset-demo`, Tabs: Chat 8501, Cockpit 8502, Kafbat 8080), dann der
  Happy Path aus § 9 mit Zeitangaben, was zu tippen und worauf zu zeigen ist, plus ein
  Abschnitt „Falls etwas schiefgeht“.

## 11. Dem Builder überlassen

- Ob der Worker die Datenbank über die bestehenden async-Repositories oder eigene Abfragen
  beschreibt; ob das Cockpit sync oder per `asyncio.run` liest.
- Genaue Formulierung der `summary`-Texte innerhalb der Regeln aus § 5.
- Anzahl der Folien in Teil 2 des Vortrags.
- Gestaltung der Cockpit-Karten im vorhandenen Theme.
