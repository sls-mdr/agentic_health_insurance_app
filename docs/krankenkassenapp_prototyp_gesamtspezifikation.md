# Gesamtspezifikation: Agentische Krankenkassen-App als Schulungsprototyp

**Status:** Fachlich und technisch freigegebener Entwurf  
**Datum:** 27. Oktober 2026  
**Projektziel:** Lauffähiger Prototyp innerhalb von drei Wochen  
**Kontext:** Schulungsprojekt zu LangChain, LangGraph, RAG, Function Calling und ereignisgetriebener Architektur

> **Wichtiger Hinweis:** Alle Personen, Gesundheitsdaten, Leistungsdaten, Termine, Bescheide und Vorgänge in diesem Prototyp sind vollständig fiktiv. Der Prototyp bildet keine produktive Krankenkassenanwendung ab. Er stellt keine Diagnose, gibt keine individuelle Behandlungsempfehlung und ersetzt keine medizinische, pflegerische oder rechtliche Beratung.

---

## 1. Ziel und Umfang

Der Prototyp bietet fiktiven Versicherten ein Chat-Interface. Die Person startet jeden Prozess in natürlicher Sprache. Ein zentraler LangGraph erkennt das Anliegen und startet einen spezialisierten Teilgraphen.

Der Prototyp soll vor allem zeigen:

- LangChain und LangGraph,
- einen Hauptgraphen mit fachlichen Teilgraphen,
- lokale und externe Sprachmodelle,
- use-case-abhängiges Modellrouting,
- OpenAI-kompatibles Function Calling,
- RAG mit ChromaDB,
- PostgreSQL als verbindliche Datenquelle,
- bestätigtes Langzeitgedächtnis,
- Human-in-the-Loop vor Aktionen mit Außenwirkung,
- zwei fachliche Microservices,
- Live-Abfragen externer Datenquellen,
- Kafka als nachvollziehbares Ereignis- und Audit-Protokoll,
- eine lokale Docker-Laufzeit und einen späteren Cloud-Pfad.

### 1.1 Technische Randbedingungen

- Alle selbst entwickelten Dienste verwenden **Python 3.13**.
- Der Prototyp läuft auf einem **MacBook Pro 2022 mit M2, 8 CPU-Kernen und 16 GB RAM**.
- Die lokale Laufzeit verwendet Docker Compose.
- Streamlit ist die Kundenoberfläche.
- FastAPI stellt das zentrale Backend bereit.
- Kafka und Kafbat UI bilden die interne Sicht für fiktive Mitarbeitende.
- PostgreSQL speichert Fach- und Profildaten.
- ChromaDB speichert semantisches Gedächtnis und RAG-Wissen.
- Ollama stellt optional ein kleines lokales Modell über HTTP bereit.
- Externe Modelle werden über APIs angesprochen.
- Alle Modellzugriffe laufen durch eine gemeinsame Modellabstraktion.

### 1.2 Prioritäten

Die Auswahl und Umsetzung folgt dieser Reihenfolge:

1. technische Vielfalt,
2. fachliche Glaubwürdigkeit,
3. Umsetzbarkeit in drei Wochen,
4. Präsentationswirkung.

### 1.3 Sieben Kern-Use-Cases

1. Leistungsnachweis anzeigen
2. Situative Gesundheits- und Versorgungsberatung
3. Terminbuchungsservice
4. Krankenhaus- und Zweitmeinungs-Navigator
5. Bescheid erklären und Widerspruch vorbereiten
6. Pflege-Lotse für Angehörige
7. Stammdaten ändern

Weitere Ideen bleiben im Backlog:

- DSGVO-Auskunft nach Artikel 15,
- Krankengeld- und Fristenbegleiter,
- Präventionskurs-Finder.

---

## 2. Leitprinzipien

### 2.1 Eine Chat-Oberfläche

Alle sieben Prozesse beginnen im selben Chat. Die versicherte Person muss keine technische Funktion auswählen. Sie beschreibt ihr Anliegen in natürlicher Sprache.

### 2.2 Tools liefern Fakten

Tools liefern strukturierte Fakten. Sie verfassen keine fertige Kundenantwort. Der Agent formuliert aus den Tool-Ergebnissen eine verständliche Textantwort.

### 2.3 Keine autonome Außenwirkung

Der Agent darf eine Aktion mit Außenwirkung nur nach ausdrücklicher Bestätigung ausführen. Dies gilt insbesondere für:

- Datenänderungen,
- Terminbuchungen und Stornierungen,
- Rückrufanforderungen,
- Dokumenterzeugung,
- Vorgangsanlagen,
- Speicherung neuen Profilwissens,
- Übertragung personenbezogener Angaben an externe Dienste.

### 2.4 Use-case-abhängige Datenfreigabe

Jeder Teilgraph besitzt eine feste Richtlinie. Die Richtlinie definiert:

- erlaubte Modelle,
- erlaubte Datenfelder,
- erlaubte Tools,
- erlaubte externe Dienste,
- notwendige Bestätigungen,
- Rückfallverhalten,
- maximale Laufzeiten.

Das Modell darf diese Richtlinie nicht verändern.

### 2.5 Nachvollziehbare Ursache und Wirkung

Jede fachliche Änderung muss bis zur auslösenden Kundeneingabe zurückverfolgt werden können. Dafür verwendet das System:

- `event_id`,
- `correlation_id`,
- `causation_id`,
- `conversation_id`,
- `idempotency_key`,
- Bestätigungsreferenzen,
- Vorher- und Nachher-Zustände.

### 2.6 Klare Sprache

Die Spezifikation und die späteren Kundentexte verwenden:

- kurze Sätze,
- aktive Formulierungen,
- eindeutige Akteure,
- möglichst eine Aussage oder Anweisung je Satz,
- erklärte Fachbegriffe,
- keine reißerische oder werbliche Sprache.

Dies überträgt zentrale Prinzipien von Simplified Technical English sinngemäß auf deutsche Texte. Es wird keine formale ASD-STE100-Konformität behauptet.

---

## 3. Zielarchitektur

```mermaid
flowchart LR
    U[Versicherte Person] --> UI[Streamlit]
    UI --> API[FastAPI Backend]

    subgraph ORCH[Zentrale Orchestrierung]
        API --> LG[LangGraph Hauptgraph]
        LG --> SAFE[Sicherheitsprüfung]
        LG --> ROUTE[Use-Case-Router]
        LG --> POLICY[ModelPolicy]
        LG --> APPROVE[Bestätigung]
        LG --> ANSWER[Textantwort]
    end

    ROUTE --> SG1[Leistungsnachweis]
    ROUTE --> SG2[Versorgungsberatung]
    ROUTE --> SG3[Terminbuchung]
    ROUTE --> SG4[Krankenhaus-Navigator]
    ROUTE --> SG5[Bescheid und Widerspruch]
    ROUTE --> SG6[Pflege-Lotse]
    ROUTE --> SG7[Stammdatenänderung]

    POLICY --> LOCAL[Ollama / lokales Modell]
    POLICY --> CLOUD[Cloud-Modelle]

    SG3 --> APPT[Termin-Microservice]
    SG4 --> HOSP[Krankenhausdaten-Microservice]
    HOSP --> EXT[Externe Klinikdaten]

    LG --> PG[(PostgreSQL)]
    LG --> CH[(ChromaDB)]
    LG --> RAG[RAG-Wissensbasis]

    API --> OUTBOX[(Transactional Outbox)]
    APPT --> OUTBOX
    HOSP --> OUTBOX
    OUTBOX --> KAFKA[Kafka]
    KAFKA --> KUI[Kafbat UI]
```

### 3.1 Streamlit

Streamlit ist ausschließlich die Oberfläche für fiktive Versicherte.

Streamlit übernimmt:

- Auswahl eines der 50 Testprofile,
- Chat in natürlicher Sprache,
- Anzeige von Rückfragen,
- Anzeige von Aktionen vor der Bestätigung,
- Erteilung oder Ablehnung einer Bestätigung,
- Anzeige verständlicher Textantworten.

Streamlit erhält keinen direkten Datenbankzugriff. Streamlit führt keine fachlichen Tools aus.

### 3.2 FastAPI und LangGraph

FastAPI stellt die Schnittstelle zwischen Streamlit und dem Agentensystem bereit.

Der Hauptgraph übernimmt:

1. Sitzung und Testprofil laden.
2. Nachricht als Ereignis erfassen.
3. Eingabe auf Sicherheitsrisiken prüfen.
4. Anliegen erkennen.
5. relevantes Profilwissen laden.
6. Modell- und Datenrichtlinie anwenden.
7. passenden Teilgraphen starten.
8. fehlende Angaben erfragen.
9. Aktionen mit Außenwirkung bestätigen lassen.
10. Tools kontrolliert ausführen.
11. Tool-Ergebnisse prüfen.
12. Antwort als Text formulieren.

Der Hauptgraph wird mit einem PostgreSQL-Checkpointer kompiliert. Jeder Teilgraph wird als sichtbarer Knoten eingebunden. Dadurch bleiben Zustände, Unterbrechungen und Wiederaufnahme nachvollziehbar.

### 3.3 Fachliche Microservices

#### Terminservice

Der Terminservice übernimmt:

- Arztsuche,
- Filterung nach Fachgebiet,
- Kennzeichnung früherer Arztkontakte,
- Suche ab Wohn- oder Arbeitsort,
- Verkehrsmittel und Fahrtzeit,
- freie Termine,
- simulierte Reservierung,
- Buchung und Stornierung.

Der Dienst zeigt ein transaktionales Muster. Schreibende Aufrufe sind idempotent.

#### Krankenhausdaten-Service

Der Krankenhausdaten-Service übernimmt:

- Live-Abfrage öffentlicher Krankenhausdaten,
- Zuordnung von Fachgebiet, ICD oder OPS,
- Fallzahlen,
- Personalausstattung,
- Qualitätsinformationen,
- Datenstand und Quellen,
- Normalisierung fremder Datenformate.

Der Dienst verwendet bei einem Ausfall keine Ersatz- oder Demodaten. Er beendet die betroffene Recherche kontrolliert.

### 3.4 Verantwortungsgrenze

Die beiden Microservices sind keine frei handelnden Agenten. Sie stellen eng begrenzte APIs bereit. Der zentrale Orchestrator behält die Kontrolle über:

- Modellwahl,
- Gesprächskontext,
- Datenfreigabe,
- Einwilligung,
- Bestätigung,
- Tool-Ausführung,
- Kundenantwort.

---

## 4. Agenten-, Modell- und Tool-Ausführung

### 4.1 Ablauf einer Nachricht

```mermaid
sequenceDiagram
    actor V as Versicherte Person
    participant S as Streamlit
    participant A as FastAPI
    participant G as LangGraph
    participant P as ModelPolicy
    participant M as Modell
    participant T as Tool oder Microservice
    participant D as PostgreSQL
    participant K as Kafka

    V->>S: Anliegen in natürlicher Sprache
    S->>A: Nachricht und Sitzung
    A->>G: Graph fortsetzen
    G->>K: user.message.received
    G->>P: Use Case und Datenbedarf prüfen
    P-->>G: Modell und erlaubte Daten
    G->>M: Minimierter Kontext und Tool-Schemas
    M-->>G: Text, Rückfrage oder Tool-Vorschlag
    G->>G: Schema, Rechte und Sicherheitsregeln prüfen

    alt Aktion mit Außenwirkung
        G-->>S: Aktion und Daten zur Bestätigung
        S-->>V: Bestätigungsfrage
        V->>S: Bestätigen oder ablehnen
        S->>A: Entscheidung
        A->>G: Graph fortsetzen
    end

    alt Aktion freigegeben
        G->>T: Validierter Tool-Aufruf
        T->>D: Lesen oder atomar ändern
        T-->>G: Strukturiertes Ergebnis
        G->>K: tool.execution.completed
        G->>M: Fakten für Textantwort
        M-->>G: Antwortentwurf
        G->>G: Antwort prüfen
        G-->>S: Textantwort
    else Aktion abgelehnt oder unzulässig
        G->>K: action.rejected
        G-->>S: Verständliche Abbruchmeldung
    end
```

### 4.2 Function Calling

Die Modelle führen keine Python-Funktion selbst aus. Sie liefern einen strukturierten Vorschlag.

1. Der Orchestrator sendet die erlaubten Function-Schemas.
2. Das Modell wählt gegebenenfalls eine Funktion.
3. Pydantic validiert Namen und Argumente.
4. Die ModelPolicy prüft Use Case, Daten und Berechtigung.
5. LangGraph holt bei Außenwirkung eine Bestätigung ein.
6. Python führt das Tool aus.
7. Das Tool liefert strukturierte Fakten.
8. Das Modell formuliert daraus eine Textantwort.

Die Anwendung behandelt keinen, einen oder mehrere Tool-Vorschläge. Cloud-Modelle verwenden nach Möglichkeit strikte JSON-Schemata. Python prüft zusätzlich die fachliche Bedeutung.

### 4.3 Tool-Vertrag

Jedes Tool besitzt:

- einen eindeutigen Namen,
- genau einen fachlichen Zweck,
- ein Pydantic-Eingabemodell,
- ein Pydantic-Ergebnismodell,
- erlaubte Use Cases,
- eine Datenklassifikation,
- ein Kennzeichen für Außenwirkung,
- ein Zeitlimit,
- definierte Fehlercodes,
- eine Idempotenzregel.

Ein Tool liefert Fakten, zum Beispiel:

```yaml
status: success
appointment_id: APT-1042
physician_name: Praxis am Park
starts_at: 2026-11-04T09:30:00+01:00
travel_minutes_from_home: 24
travel_mode: public_transport
```

Der Agent formuliert daraus eine Kundenantwort.

### 4.4 Tool-Gruppen

#### Versichertendaten

- `get_insured_profile`
- `get_benefit_history`
- `get_previous_physicians`
- `validate_master_data_change`
- `update_master_data`

#### Profilgedächtnis

- `search_conversation_memory`
- `propose_profile_fact`
- `save_confirmed_profile_fact`

#### Versorgung und Wissen

- `search_verified_health_information`
- `classify_urgency_by_rules`
- `find_contact_point`
- `request_callback`

#### Termin-Microservice

- `search_physicians`
- `calculate_travel_options`
- `search_appointments`
- `book_appointment`
- `cancel_appointment`

#### Krankenhausdaten-Microservice

- `search_hospitals`
- `get_hospital_services`
- `get_case_numbers`
- `get_staffing_information`
- `get_quality_information`

#### Dokumente und Fristen

- `extract_notice_content`
- `search_legal_knowledge`
- `calculate_deadline`
- `create_objection_draft`

### 4.5 Modellrollen

| Rolle | Standardroute | Aufgabe |
|---|---|---|
| `LOCAL_PRIVATE` | Ollama | Leistungsdaten, Bescheiddaten, Stammdaten, einfache Klassifikation |
| `CLOUD_STANDARD` | externe Responses API | allgemeine RAG-Antworten und sprachliche Aufbereitung |
| `CLOUD_REASONING` | externes Reasoning-Modell | komplexe Versorgungsfragen und mehrstufige Abwägungen |

Eine zentrale `ModelRegistry` definiert je Modell:

- Anbieter,
- Modellname,
- `base_url`,
- API-Schlüssel aus Umgebungsvariablen,
- unterstützte Fähigkeiten,
- erlaubte Datenklasse,
- Function Calling,
- strikte Schemas,
- Reasoning-Konfiguration,
- Timeout und Wiederholungen.

### 4.6 Lokales Modell

Für das MacBook ist ein Modell mit ungefähr 3 bis 4 Milliarden Parametern vorgesehen.

Primärer Kandidat:

- Qwen 3 oder eine vergleichbare 4B-Instruct-Variante in 4-Bit-Quantisierung.

Rückfallkandidat:

- Llama 3.2 3B Instruct in 4-Bit-Quantisierung.

Das lokale Modell wird anhand eines festen Evaluationssatzes ausgewählt. Nur ein lokales Modell wird gleichzeitig geladen.

### 4.7 Cloud-Datenfilter

Vor jedem externen Modellaufruf erstellt ein deterministischer Python-Knoten ein neues Datenobjekt. Er übernimmt nur erlaubte Felder.

Beispiele:

- Das Krankenhausmodell erhält Region und Behandlungsbereich. Es erhält keine vollständige Leistungshistorie.
- Der Terminagent erhält Fachgebiet, Startpunkte und Mobilitätsoptionen. Frühere Arztkontakte werden nur bei erlaubter Policy übermittelt.
- Das Reasoning-Modell für ein Hilfegesuch erhält die notwendige Situationsbeschreibung. Es erhält keine Versichertennummer.
- Der Leistungsnachweis bleibt vollständig im lokalen Verarbeitungspfad.

### 4.8 Sicherheitsknoten

Der Sicherheitsknoten läuft vor dem fachlichen Router. Er prüft:

- Hinweise auf akute Gefahr,
- Versuche, fremde Profile abzurufen,
- Prompt-Injection-Muster,
- unzulässige Tool-Anforderungen,
- nicht erlaubte Datenweitergabe.

Bei einer möglichen akuten Gefahr startet der Graph einen festen Krisenpfad. Ein Reasoning-Modell darf den Ton unterstützen. Es darf den Krisenpfad nicht abschalten.

### 4.9 Fehlerverhalten

- Ein ungültiger Tool Call wird einmal mit einer klaren Korrekturanweisung zurückgegeben.
- Der zweite ungültige Versuch beendet den Vorgang kontrolliert.
- Ein Timeout erzeugt keine automatische Datenänderung.
- Ein externer Ausfall führt nicht zu unbemerkten Ersatzdaten.
- Eine schreibende Aktion schlägt geschlossen fehl, wenn der Audit-Auftrag nicht gesichert werden kann.
- Technische Details erscheinen in Audit und Logs. Sie erscheinen nicht ungefiltert im Kundenchat.

---

## 5. Datenmodell und Gedächtnis

### 5.1 PostgreSQL

PostgreSQL speichert den aktuellen fachlichen Zustand.

| Bereich | Tabellen | Zweck |
|---|---|---|
| Versicherte | `insured_person`, `family_relation` | Fiktive Personen und Familienbeziehungen |
| Stammdaten | `address`, `master_data_history` | Aktuelle Werte und Änderungshistorie |
| Leistungen | `treatment`, `diagnosis`, `benefit_record` | Behandlungen, Diagnosen und Leistungen |
| Profil | `profile_fact`, `profile_fact_consent` | Bestätigte Profilinformationen und Einwilligung |
| Versorgung | `physician`, `physician_visit` | Praxen und frühere Kontakte |
| Termine | `appointment`, `appointment_booking` | Termine und Buchungen |
| Vorgänge | `case`, `document`, `callback_request` | Vorgänge, Dokumente und Rückrufe |
| Agent | `conversation`, `message`, Checkpoint-Tabellen | Sitzungen, Nachrichten und Graphzustand |
| Audit | `audit_outbox` | Noch nicht oder bereits veröffentlichte Ereignisse |

Stammdaten und Profilwerte erhalten Gültigkeitszeiträume.

### 5.2 Seed-Daten

Ein reproduzierbares Seed-Skript erzeugt:

- 50 fiktive Versicherte,
- unterschiedliche Altersgruppen,
- Haushalte und Eltern-Kind-Beziehungen,
- Wohn- und Arbeitsorte,
- Profile mit und ohne Auto,
- leere Profilfelder,
- fiktive Behandlungen und Diagnosen,
- frühere Arztkontakte,
- laufende und abgeschlossene Vorgänge,
- fiktive Bescheide,
- fiktive Pflegesituationen.

Ein fester Zufallswert erzeugt immer denselben Datenbestand. Jeder Use Case erhält mindestens ein Standardprofil und ein Sonderfallprofil.

### 5.3 ChromaDB

ChromaDB erhält getrennte Collections:

| Collection | Inhalt |
|---|---|
| `conversation_memory` | Freigegebene Ausschnitte früherer Chats |
| `profile_context` | Kontext zu bestätigten Profilfakten |
| `health_knowledge` | Geprüfte Informations- und Beratungsinhalte |
| `legal_knowledge` | Informationen zu Bescheiden, Fristen und Widerspruch |
| `care_knowledge` | Informationen für den Pflege-Lotsen |

Versichertenspezifische Inhalte enthalten immer die `insured_person_id` als Filter. Fachwissen und persönliches Gedächtnis werden getrennt gespeichert.

### 5.4 Bestätigtes Profilwissen

Der Agent speichert neues Profilwissen nur nach ausdrücklicher Zustimmung.

```mermaid
flowchart TD
    A[Person nennt relevantes Detail] --> B[Agent erkennt Kandidaten]
    B --> C{Detail bereits bekannt?}
    C -- Ja --> D[Keine neue Speicherung]
    C -- Nein --> E[Speicherung konkret anbieten]
    E --> F{Person stimmt zu?}
    F -- Nein --> G[Nicht dauerhaft speichern]
    F -- Ja --> H[Profilwert validieren]
    H --> I[PostgreSQL aktualisieren]
    I --> J[Kontext in ChromaDB speichern]
    J --> K[Audit-Ereignis veröffentlichen]
```

Beispiel:

> Sie haben erwähnt, dass Sie kein Auto nutzen. Darf ich diese Information speichern und bei späteren Termin- und Arztsuchen berücksichtigen?

Die Einwilligung gilt nur für die konkret benannte Information.

### 5.5 Widersprüchliche Profilwerte

Ein neuer Wert überschreibt keinen alten Wert ohne Bestätigung.

Nach der Bestätigung:

- erhält der alte Wert ein `valid_to`,
- entsteht ein neuer aktueller Wert,
- bleibt die Historie erhalten,
- wird neuer Gesprächskontext gespeichert,
- entsteht ein Ereignis mit Vorher- und Nachher-Wert.

---

## 6. Kafka und Audit-Trail

### 6.1 Topics

| Topic | Inhalt |
|---|---|
| `customer-interactions` | Kundeneingaben, Rückfragen und Bestätigungen |
| `agent-decisions` | Routing, Modellwahl und Policy-Entscheidungen |
| `tool-executions` | Tool-Aufrufe und Ergebnisse |
| `domain-events` | Fachliche Änderungen und Vorgänge |
| `security-events` | Krisenpfade, verweigerte Zugriffe und Policy-Verstöße |
| `dead-letter-events` | Nicht verarbeitete Ereignisse |

Die Nachrichten verwenden versioniertes JSON. Pydantic-Modelle bilden im Prototyp den verbindlichen Vertrag.

### 6.2 Ereignisumschlag

Jedes Ereignis enthält mindestens:

```text
event_id
event_type
event_version
occurred_at
correlation_id
causation_id
conversation_id
insured_person_id
use_case
actor_type
source_service
data_classification
payload
```

Optionale Felder:

```text
model_route
tool_name
idempotency_key
consent_reference
confirmation_reference
status
error_code
```

### 6.3 Ursache und Wirkung

Beispiel für eine Stammdatenänderung:

```text
1. customer.message.received
2. intent.master_data_change.detected
3. tool.master_data.validation_completed
4. action.confirmation.requested
5. action.confirmation.granted
6. master_data.change.requested
7. master_data.changed
8. assistant.response.sent
```

Alle Ereignisse verwenden dieselbe `correlation_id`. Jedes Folgeereignis verweist mit `causation_id` auf den direkten Auslöser.

### 6.4 Datenschutz im Audit

- Kafka speichert keine API-Schlüssel oder Passwörter.
- Systemprompts werden nicht gespeichert.
- Interne Reasoning-Inhalte werden nicht gespeichert.
- Leistungs- und Diagnosedaten werden möglichst referenziert, nicht dupliziert.
- Vorher- und Nachher-Werte werden nur bei notwendiger Nachvollziehbarkeit gespeichert.
- Kafbat UI ist eine getrennte interne Demonstrationsoberfläche.

### 6.5 Transactional Outbox

Schreibende Aktionen verwenden eine Transactional Outbox.

1. Die Person bestätigt die Aktion.
2. Das Tool prüft Berechtigung und Eingaben.
3. Das Tool schreibt Fachänderung und Outbox-Eintrag in derselben Transaktion.
4. Ein Worker veröffentlicht das Ereignis in Kafka.
5. Der Worker markiert den Eintrag als veröffentlicht.

Wenn der Outbox-Eintrag nicht gespeichert werden kann, wird die gesamte Transaktion zurückgesetzt.

### 6.6 Idempotenz

Jede schreibende Aktion erhält einen `idempotency_key`.

Bei einer Wiederholung:

- führt das Tool die Aktion nicht erneut aus,
- liefert es das vorhandene Ergebnis,
- erzeugt es keine zweite Buchung,
- protokolliert es den Wiederholungsversuch.

---

## 7. Laufzeit und Projektstruktur

### 7.1 Dienste

| Dienst | Aufgabe |
|---|---|
| `streamlit-ui` | Kundenoberfläche |
| `orchestrator-api` | FastAPI, Hauptgraph, Teilgraphen und Policies |
| `outbox-worker` | Veröffentlichung gesicherter Audit-Ereignisse |
| `appointment-service` | Arztsuche, Fahrtzeiten und Terminbuchung |
| `hospital-service` | Live-Abruf und Normalisierung von Krankenhausdaten |
| `postgres` | Fachliche Daten und LangGraph-Checkpoints |
| `chromadb` | RAG und semantisches Gedächtnis |
| `kafka` | Ereignisprotokoll |
| `kafbat-ui` | Interne Sicht auf Ereignisse |
| `ollama` | Optionaler lokaler Modellserver |
| `migration` | Datenbankschema und Seed-Daten |

### 7.2 Betriebsprofile

#### `local`

- verwendet Ollama,
- startet Daten- und Anwendungsdienste lokal,
- nutzt externe Modelle nur für freigegebene Use Cases.

#### `demo`

- lädt reproduzierbare Seed-Daten,
- verwendet festgelegte Modellparameter,
- aktiviert Kafbat UI,
- setzt vorbereitete Testszenarien zurück.

### 7.3 Readiness

Alle langlebigen Dienste erhalten Healthchecks.

- PostgreSQL prüft die Verbindungsbereitschaft.
- ChromaDB prüft die API.
- Kafka prüft den Broker.
- FastAPI bietet `/health/live` und `/health/ready`.
- Microservices bieten eigene Readiness-Endpunkte.
- Ollama prüft API und Modellverfügbarkeit.

Docker Compose wartet mit `service_healthy` auf zwingende Abhängigkeiten. Die Anwendung besitzt zusätzlich Zeitlimits, begrenzte Wiederholungen und Wiederverbindung.

### 7.4 Projektstruktur

```text
apps/
  streamlit_ui/
  orchestrator_api/
  appointment_service/
  hospital_service/
  outbox_worker/

packages/
  domain/
  agent_graphs/
  model_gateway/
  tool_contracts/
  event_contracts/
  data_access/
  security/
  observability/

tests/
  unit/
  integration/
  contract/
  graph/
  end_to_end/
  model_evaluation/

infra/
  compose/
  migrations/
  seed/
```

### 7.5 Technische Grundsätze

- Python 3.13 für alle selbst entwickelten Dienste
- `pyproject.toml` als Projektkonfiguration
- exakt fixierte Abhängigkeiten
- SQLAlchemy und Alembic
- Pydantic für Verträge
- asynchrone HTTP-Aufrufe mit Zeitlimits
- eigene Modellabstraktion
- keine Geschäftslogik in API-Routen
- keine direkten Datenbankänderungen durch Modelle
- keine freien SQL- oder Shell-Tools
- idempotente schreibende Tools
- strukturierte Logs ohne Modellgedanken

---

## 8. Teststrategie

### 8.1 Unit-Tests

- ModelPolicy und Datenfreigabe
- Tool-Argumente
- Fristenberechnung
- Vorher-Nachher-Ermittlung
- Ereignisumschlag
- Idempotenzschlüssel
- Krisenregeln
- ChromaDB-Profilfilter

### 8.2 Graph-Tests

Jeder Teilgraph wird mit simulierten Modellen und Tools geprüft:

- korrekte Route,
- notwendige Rückfragen,
- Unterbrechung vor Außenwirkung,
- Fortsetzung nach Bestätigung,
- Abbruch nach Ablehnung,
- ungültiger Tool Call,
- Timeout,
- Krisenpfad.

### 8.3 Contract-Tests

- Orchestrator gegen Terminservice
- Orchestrator gegen Krankenhausdaten-Service
- Python-Tool gegen Modellschema
- Outbox gegen Kafka-Ereignis
- Streamlit gegen FastAPI

### 8.4 Integrationstests

- PostgreSQL-Transaktion und Outbox
- ChromaDB mit Profilfilter
- Kafka-Veröffentlichung
- Kafbat-lesbare Ereigniskette
- Ollama über OpenAI-kompatible API
- LangGraph-Checkpointer und Wiederaufnahme

### 8.5 Modelltests

Ein fester Evaluationssatz prüft:

- korrekte Tool-Auswahl,
- gültige Argumente,
- keine erfundenen Fakten,
- verständliche deutsche Antworten,
- keine unerlaubte Datenweitergabe,
- angemessene Rückfragen,
- Antwortzeit.

### 8.6 End-to-End-Tests

Jede Story erhält:

- einen erfolgreichen Hauptablauf,
- einen Ablehnungs- oder Fehlerfall.

Gesamttests prüfen zusätzlich:

- Profilwechsel trennt Sitzungen.
- Wiederholte Bestätigung erzeugt keine doppelte Aktion.
- Ein Microservice-Ausfall blockiert keine unabhängigen Use Cases.
- Nicht erlaubte Cloud-Daten werden entfernt.
- Jede Änderung ist über Kafka zur Eingabe zurückverfolgbar.

### 8.7 Definition of Done

Eine Story gilt als umgesetzt, wenn:

- natürliche Sprache den Prozess startet,
- der richtige Teilgraph aktiv wird,
- Tools strukturierte Verträge verwenden,
- die ModelPolicy technisch geprüft wird,
- Außenwirkungen eine Bestätigung benötigen,
- das Tool keine Fakten erfindet,
- eine verständliche Textantwort erscheint,
- notwendige Kafka-Ereignisse vorhanden sind,
- Haupt- und Fehlerfall getestet sind,
- ein reproduzierbares Demoprofil existiert.

---

## 9. Drei-Wochen-Plan

### Woche 1: Technisches Fundament

- Repository und Python-3.13-Projekt anlegen
- Docker Compose erstellen
- PostgreSQL, ChromaDB, Kafka und Kafbat UI starten
- FastAPI und Streamlit verbinden
- 50 Profile und Fachdaten erzeugen
- ModelRegistry und ModelPolicy implementieren
- Ollama und externe Modell-API anbinden
- Hauptgraph und Checkpointer erstellen
- Outbox und Ereignisumschlag implementieren
- Leistungsnachweis vollständig umsetzen

**Abnahme:** Eine Person fragt nach ihrem Leistungsnachweis. Das lokale Modell formuliert die Antwort. Kafbat UI zeigt die Ereigniskette.

### Woche 2: Aktionen und Microservices

- Stammdatenänderung umsetzen
- Profilgedächtnis mit Zustimmung umsetzen
- Terminservice entwickeln
- Termin-Teilgraph implementieren
- Krankenhausdaten-Service entwickeln
- Krankenhaus-Navigator implementieren
- Bestätigungs- und Idempotenzmuster vereinheitlichen
- Contract- und Integrationstests ergänzen

**Abnahme:** Eine Person ändert eine Adresse, speichert ein Profilmerkmal, sucht einen Termin und ruft Krankenhausinformationen ab.

### Woche 3: Beratung, Dokumente und Stabilisierung

- situative Gesundheits- und Versorgungsberatung
- Krisenpfad
- Bescheid- und Widerspruchsprozess
- Pflege-Lotse
- ModelPolicies vervollständigen
- End-to-End-Tests schreiben
- Fehlermeldungen vereinheitlichen
- Demo-Reset implementieren
- Dokumentation und Vorführskript erstellen
- Zeitpuffer reservieren

**Abnahme:** Alle sieben Demoabläufe funktionieren nach einem vollständigen Reset.

---

# 10. Umsetzungsbereite User Stories

## Story 1: Leistungsnachweis anzeigen

### User Story

> Als versicherte Person möchte ich meine gespeicherten Behandlungen, Diagnosen und Leistungen über einen frei gewählten Zeitraum abrufen, damit ich einen verständlichen Überblick über meine Leistungsdaten erhalte.

### Vorbedingungen

- Ein fiktives Profil ist ausgewählt.
- Für das Profil liegen Leistungsdaten in PostgreSQL vor.
- Das lokale Modell ist erreichbar.
- Der Use Case ist ausschließlich für die eigenen Daten freigegeben.

### Hauptablauf

1. Die Person fragt in natürlicher Sprache nach ihrem Leistungsnachweis.
2. Der Teilgraph klärt bei Bedarf Zeitraum und Detailgrad.
3. `get_benefit_history` liest die Daten aus PostgreSQL.
4. Ein Python-Knoten gruppiert die Ergebnisse.
5. Das lokale Modell formuliert eine verständliche Textantwort.
6. Der Agent bietet allgemeine Begriffserklärungen an.
7. Kafka protokolliert Anfrage, Abruf, Modellroute und Antwort.

### Modelle und Tools

- Modell: `LOCAL_PRIVATE`
- Tools: `get_benefit_history`, optional `search_verified_health_information`
- Kein Cloud-Modell erhält Leistungs- oder Diagnosedaten.

### Daten und Bestätigung

- PostgreSQL: Behandlungen, Diagnosen, Leistungen, Leistungserbringende
- ChromaDB: allgemeine Erläuterungen
- Keine Datenänderung
- Keine Bestätigung erforderlich

### Ereignisse

- `customer.message.received`
- `intent.benefit_history.detected`
- `tool.benefit_history.requested`
- `tool.benefit_history.completed`
- `model.local.response.created`
- `assistant.response.sent`

### Fehlerfälle

- Zeitraum fehlt oder ist unklar.
- Es liegen keine Daten vor.
- Das lokale Modell ist nicht erreichbar.
- Die Anfrage betrifft ein anderes Profil.
- Eine Diagnose ist nicht eindeutig erklärbar.

### Akzeptanzkriterien

- **Gegeben** ein Profil mit Leistungsdaten, **wenn** die Person nach allen Behandlungen fragt, **dann** zeigt das System nur ihre gespeicherten Daten.
- **Gegeben** ein Zeitraum, **wenn** das Tool Daten abruft, **dann** liegen alle Ergebnisse in diesem Zeitraum.
- **Gegeben** ein Zeitraum ohne Daten, **wenn** die Abfrage endet, **dann** erklärt der Agent eindeutig, dass keine Einträge vorliegen.
- **Gegeben** datenschutzkritische Leistungsdaten, **wenn** die Antwort erstellt wird, **dann** verarbeitet nur das lokale Modell diese Daten.
- **Gegeben** eine erfolgreiche Antwort, **wenn** Mitarbeitende die Ereignisse prüfen, **dann** können sie den Abruf zur Eingabe zurückverfolgen.
- **Gegeben** einen Modellfehler, **wenn** keine sichere Antwort entsteht, **dann** zeigt das System keine unvollständige oder erfundene Übersicht.

---

## Story 2: Situative Gesundheits- und Versorgungsberatung

### User Story

> Als versicherte Person in einer belastenden gesundheitlichen Situation möchte ich ernst genommen und zu geeigneten nächsten Schritten geführt werden, damit ich passende Informationen und Versorgungsangebote finde.

### Beispielsätze

- „Mein Kind kommt ins Krankenhaus und hat Angst. Was kann ich tun?“
- „Ich habe seit Tagen schlimme Gedanken. Wie sollte ich damit umgehen?“

### Vorbedingungen

- Geprüfte Informations- und Kontaktdaten stehen bereit.
- Krisenregeln sind deterministisch implementiert.
- Die ModelPolicy begrenzt die Daten für externe Modelle.
- Der Agent stellt keine Diagnose.
- Der Agent gibt keine individuelle Behandlungsempfehlung.

### Hauptablauf

1. Der Sicherheitsknoten prüft die Eingabe auf Warnsignale.
2. Bei möglicher akuter Gefahr startet der feste Krisenpfad.
3. Andernfalls stellt der Teilgraph wenige gezielte Rückfragen.
4. Ein regelbasierter Knoten bestimmt eine vorläufige Dringlichkeitsstufe.
5. Ein Reasoning-Modell ordnet freigegebene Informationen ein.
6. Der Agent nennt Anlaufstellen und nächste Schritte.
7. Er kann einen Termin oder Rückruf vorbereiten.
8. Vor der Kontaktaufnahme zeigt er Ziel, Daten und Wirkung.
9. Erst nach Bestätigung führt er das Tool aus.

### Modelle und Tools

- Modelle: `CLOUD_REASONING`; lokal für Vorprüfung und Datenfilter
- Tools: `classify_urgency_by_rules`, `search_verified_health_information`, `find_contact_point`, `request_callback`
- Der feste Krisenpfad hat Vorrang.

### Bestätigung

Erforderlich für:

- Rückruf,
- Terminbuchung,
- Übertragung personenbezogener Angaben an externe Dienste.

### Ereignisse

- `customer.message.received`
- `security.screening.completed`
- `urgency.classified`
- `crisis.path.activated` oder `advice.path.activated`
- `action.confirmation.requested`
- `callback.requested` oder `appointment.requested`
- `assistant.response.sent`

### Fehlerfälle

- Wichtige Rückfragen bleiben unbeantwortet.
- Das Reasoning-Modell ist nicht erreichbar.
- Eine Anlaufstelle kann nicht geprüft werden.
- Der externe Kontakt- oder Terminservice fällt aus.

### Akzeptanzkriterien

- **Gegeben** eine Sorge ohne akute Warnsignale, **wenn** die Person um Hilfe bittet, **dann** stellt der Agent gezielte Rückfragen und bietet sachliche Schritte an.
- **Gegeben** ein definiertes Warnsignal, **wenn** die Nachricht geprüft wird, **dann** aktiviert der Graph den festen Krisenpfad.
- **Gegeben** einen aktiven Krisenpfad, **wenn** das Reasoning-Modell eine andere Route vorschlägt, **dann** bleibt der Krisenpfad aktiv.
- **Gegeben** eine geplante Kontaktaufnahme, **wenn** keine Bestätigung vorliegt, **dann** erzeugt das System keinen Rückruf und keine Buchung.
- **Gegeben** eine Bestätigung, **wenn** das Tool erfolgreich arbeitet, **dann** erhält die Person eine klare Textbestätigung.
- **Gegeben** eine Beratung, **wenn** die Antwort entsteht, **dann** enthält sie keine Diagnose und keine individuelle Behandlungsanweisung.
- **Gegeben** einen externen Ausfall, **wenn** keine verlässlichen Daten verfügbar sind, **dann** bricht der Agent den betroffenen Schritt ab.

---

## Story 3: Terminbuchungsservice

### User Story

> Als versicherte Person möchte ich im Chat einen passenden Arzttermin suchen und simuliert buchen, damit frühere Kontakte, Startort, Verkehrsmittel und Fahrtzeit berücksichtigt werden.

### Vorbedingungen

- Der Termin-Microservice ist erreichbar.
- Fiktive Arzt-, Praxis- und Termindaten liegen vor.
- Wohnort und Arztkontakte können gelesen werden.
- Neue Profilinformationen benötigen eine Zustimmung.

### Hauptablauf

1. Die Person beschreibt Fachgebiet, Anlass oder Terminwunsch.
2. Der Agent fragt fehlende Pflichtangaben ab.
3. Er lädt erlaubte Profilfakten und frühere Arztkontakte.
4. Er fragt bei Bedarf nach Arbeitsort oder Verkehrsmittel.
5. Er bietet eine Speicherung neuer Profilinformationen an.
6. Der Terminservice sucht Praxen und Termine.
7. Er berechnet Fahrtoptionen vom Wohn- oder Arbeitsort.
8. Das Ergebnis kennzeichnet bekannte und neue Praxen.
9. Die Person wählt einen Termin.
10. Der Agent zeigt Praxis, Zeitpunkt, Startort, Fahrtzeit und Datenweitergabe.
11. Nach Bestätigung bucht der Dienst idempotent.
12. Der Agent antwortet mit dem Tool-Ergebnis.

### Modelle und Tools

- Modelle: `LOCAL_PRIVATE`; optional `CLOUD_STANDARD` mit minimierten Suchparametern
- Tools: `get_previous_physicians`, `search_physicians`, `calculate_travel_options`, `search_appointments`, `book_appointment`
- Microservice: `appointment-service`

### Bestätigung

Getrennte Bestätigungen gelten für:

- Speicherung neuer Profilinformationen,
- externe Datenübertragung,
- Terminbuchung.

### Ereignisse

- `intent.appointment.detected`
- `profile.context.loaded`
- `profile.fact.confirmation.requested`
- `appointment.search.requested`
- `appointment.search.completed`
- `action.confirmation.requested`
- `appointment.booked`

### Fehlerfälle

- Es gibt keine passenden Termine.
- Startort oder Verkehrsmittel fehlt.
- Die Fahrtzeit kann nicht berechnet werden.
- Der Termin ist nicht mehr verfügbar.
- Der Microservice ist nicht erreichbar.
- Eine Anfrage wird doppelt gesendet.

### Akzeptanzkriterien

- **Gegeben** frühere Arztkontakte, **wenn** Praxen gesucht werden, **dann** kennzeichnet das Ergebnis bereits besuchte Praxen.
- **Gegeben** Wohn- und Arbeitsort, **wenn** kein Startort genannt ist, **dann** fragt der Agent nach dem Ausgangspunkt.
- **Gegeben** eine neue Information zum Auto, **wenn** die Person sie nennt, **dann** fragt der Agent vor der Speicherung um Erlaubnis.
- **Gegeben** mehrere Termine, **wenn** die Suche abgeschlossen ist, **dann** zeigt der Agent relevante Unterschiede als Text.
- **Gegeben** einen ausgewählten Termin, **wenn** keine Bestätigung vorliegt, **dann** wird er nicht gebucht.
- **Gegeben** eine bestätigte Buchung, **wenn** dieselbe Anfrage erneut eintrifft, **dann** entsteht kein zweiter Termin.
- **Gegeben** einen Ausfall, **wenn** Suche oder Buchung fehlschlägt, **dann** bricht der Agent ab und bietet einen späteren Versuch an.
- **Gegeben** eine erfolgreiche Buchung, **wenn** das Audit geprüft wird, **dann** führt es bis zur Kundeneingabe zurück.

---

## Story 4: Krankenhaus- und Zweitmeinungs-Navigator

### User Story

> Als versicherte Person möchte ich Krankenhäuser für einen Behandlungsbereich vergleichen, damit ich öffentlich verfügbare Informationen nachvollziehbar einordnen und nächste Schritte besprechen kann.

### Vorbedingungen

- Der Krankenhausdaten-Service ist erreichbar.
- Die externe Datenquelle ist erreichbar.
- Suchbegriffe können einem Fachgebiet, einer Diagnosegruppe oder Prozedur zugeordnet werden.
- Quelle und Berichtsjahr werden mit jedem Ergebnis geliefert.

### Hauptablauf

1. Die Person beschreibt Behandlung oder Suchfrage.
2. Der Agent klärt Behandlungsbereich, Region und Radius.
3. Der Agent fragt keine Diagnose ab, wenn eine allgemeine Bezeichnung genügt.
4. Ein Python-Knoten erstellt Suchparameter.
5. Der Microservice fragt die Quelle live ab.
6. Der Dienst normalisiert Kliniken, Leistungen, Fallzahlen, Personal und Qualitätsinformationen.
7. Der Agent erläutert Datenstand, Aussagekraft und Grenzen.
8. Er vergleicht nur gemeinsame Kriterien.
9. Er nennt keine Klinik als medizinisch „beste“ Klinik.
10. Er kann eine Beratung oder Zweitmeinung vorbereiten.
11. Eine Kontaktaufnahme erfolgt erst nach Bestätigung.

### Modelle und Tools

- Modelle: `CLOUD_REASONING`; lokal oder Python für Filterung
- Tools: `search_hospitals`, `get_hospital_services`, `get_case_numbers`, `get_staffing_information`, `get_quality_information`, optional `request_callback`
- Microservice: `hospital-service`

### Erlaubte Cloud-Daten

- Behandlungsbereich
- Region oder grober Suchort
- normalisierte öffentliche Krankenhausdaten
- Vergleichskriterien

Nicht erlaubt:

- Name,
- Versichertennummer,
- vollständige Leistungshistorie,
- nicht erforderliche Diagnosen,
- vollständiger Chatverlauf.

### Bestätigung

Erforderlich für:

- personenbezogene Übertragung,
- Rückruf,
- simulierte Kontaktaufnahme.

Eine anonymisierte Suche benötigt keine Bestätigung.

### Ereignisse

- `intent.hospital_search.detected`
- `hospital.search.requested`
- `external.source.called`
- `hospital.data.normalized`
- `hospital.comparison.created`
- `action.confirmation.requested`
- `callback.requested`

### Fehlerfälle

- Die externe Quelle ist nicht erreichbar.
- Der Bereich kann nicht sicher zugeordnet werden.
- Kriterien fehlen.
- Datenstände unterscheiden sich.
- Es gibt keine Ergebnisse.
- Das Modell leitet eine Qualitätsgarantie ab.

### Akzeptanzkriterien

- **Gegeben** einen Behandlungsbereich und eine Region, **wenn** die Person Krankenhäuser sucht, **dann** ruft das System Live-Daten über den Microservice ab.
- **Gegeben** mehrere Krankenhäuser, **wenn** der Agent sie vergleicht, **dann** nennt er Quelle und Berichtsjahr.
- **Gegeben** fehlende Werte, **wenn** die Antwort entsteht, **dann** kennzeichnet der Agent die Datenlücke.
- **Gegeben** unterschiedliche Datenstände, **wenn** ein Vergleich irreführend wäre, **dann** erklärt der Agent die Einschränkung.
- **Gegeben** hohe Fallzahlen, **wenn** der Agent sie einordnet, **dann** nennt er sie nicht als Garantie.
- **Gegeben** eine nicht erreichbare Quelle, **wenn** der Abruf scheitert, **dann** bricht das System ab und verwendet keine Ersatzdaten.
- **Gegeben** eine Kontaktaufnahme, **wenn** keine Bestätigung vorliegt, **dann** überträgt das System keine personenbezogenen Daten.
- **Gegeben** ein Ergebnis, **wenn** das Audit geprüft wird, **dann** sind Suchparameter, Quelle, Datenstand und Modellroute nachvollziehbar.

---

## Story 5: Bescheid erklären und Widerspruch vorbereiten

### User Story

> Als versicherte Person möchte ich einen fiktiven Bescheid verständlich erklären lassen und einen Widerspruch vorbereiten, damit ich mögliche nächste Schritte und Fristen erkenne.

### Vorbedingungen

- Ein fiktiver Bescheid liegt vor.
- Ein Eingangs- oder Bekanntgabedatum ist vorhanden oder kann bestätigt werden.
- Eine lokale Wissensbasis enthält geprüfte Informationen.
- Der Prototyp kennzeichnet die Erklärung als allgemeine Unterstützung.

### Hauptablauf

1. Die Person bittet um Erklärung.
2. `extract_notice_content` liest Entscheidung, Begründung, Datum und Rechtsbehelfsbelehrung.
3. Das System zeigt erkannte Kerndaten zur Kontrolle.
4. Die Person korrigiert bei Bedarf Angaben.
5. `search_legal_knowledge` ruft allgemeine Informationen ab.
6. Das lokale Modell erklärt den Bescheid.
7. Der Fristenrechner verwendet bestätigte Daten und eine passende Regel.
8. Der Agent weist auf Unsicherheiten hin.
9. Auf Wunsch sammelt er Gründe für einen Widerspruch.
10. Der Agent erzeugt einen Entwurf.
11. Er zeigt Inhalt und verwendete Daten.
12. Erst nach Bestätigung speichert er das Dokument.

### Modelle und Tools

- Modelle: `LOCAL_PRIVATE`; optional `CLOUD_STANDARD` mit anonymisiertem Text
- Tools: `extract_notice_content`, `search_legal_knowledge`, `calculate_deadline`, `create_objection_draft`
- RAG: `legal_knowledge`

### Bestätigung

Erforderlich für:

- Speicherung des Entwurfs,
- Anlage eines Widerspruchsvorgangs,
- Weitergabe an eine Beratungsstelle,
- Cloud-Übertragung von Bescheidinhalten.

### Ereignisse

- `notice.analysis.requested`
- `notice.content.extracted`
- `notice.data.confirmed`
- `deadline.calculated`
- `objection.draft.created`
- `action.confirmation.requested`
- `document.saved`

### Fehlerfälle

- Das Dokument ist unlesbar.
- Das Datum fehlt.
- Die Rechtsbehelfsbelehrung ist unklar.
- Metadaten widersprechen dem Dokument.
- Eine Frist kann nicht sicher berechnet werden.
- Es gibt keine passende Wissensregel.

### Akzeptanzkriterien

- **Gegeben** einen lesbaren Bescheid, **wenn** die Person eine Erklärung verlangt, **dann** trennt der Agent Entscheidung, Begründung und nächste Schritte.
- **Gegeben** erkannte Datumsangaben, **wenn** eine Frist berechnet werden soll, **dann** bestätigt die Person zuerst die Angaben.
- **Gegeben** eine unklare Rechtsbehelfsbelehrung, **wenn** keine sichere Frist entsteht, **dann** nennt das System kein erfundenes Enddatum.
- **Gegeben** einen Entwurf, **wenn** keine Bestätigung vorliegt, **dann** speichert das System kein Dokument und keinen Vorgang.
- **Gegeben** eine bestätigte Erzeugung, **wenn** das Tool erfolgreich arbeitet, **dann** enthält das Dokument bestätigte Gründe und Quellenverweise.
- **Gegeben** personenbezogene Bescheiddaten, **wenn** kein Cloud-Aufruf freigegeben ist, **dann** bleiben sie lokal.
- **Gegeben** eine erfolgreiche Speicherung, **wenn** das Audit geprüft wird, **dann** führen Dokument und Bestätigung zur Eingabe zurück.

---

## Story 6: Pflege-Lotse für Angehörige

### User Story

> Als versicherte oder angehörige Person möchte ich meine Pflegesituation schrittweise beschreiben, damit ich passende Informationen, nächste Schritte und ein Beratungsangebot erhalte.

### Vorbedingungen

- Geprüftes Pflegewissen liegt in ChromaDB vor.
- Der Teilgraph enthält feste Themenbereiche.
- Die Anwendung verwendet fiktive Daten.
- Der Agent entscheidet nicht über einen Pflegegrad.

### Hauptablauf

1. Die Person beschreibt ihre Situation frei.
2. Der Agent klärt, für wen sie fragt und welche Rolle sie hat.
3. Der Teilgraph fragt nur relevante Themen ab:
   - Unterstützungsbedarf,
   - Wohnsituation,
   - vorhandene Leistungen,
   - akute Belastung,
   - gewünschte Beratung.
4. Der Agent ruft passende Informationen aus `care_knowledge` ab.
5. Ein Regelknoten erstellt mögliche nächste Schritte.
6. Das Reasoning-Modell formuliert empathisch und verständlich.
7. Der Agent kennzeichnet offene Fragen.
8. Er bietet eine Pflegeberatung oder einen Rückruf an.
9. Er zeigt Kontaktzweck und Daten.
10. Erst nach Bestätigung legt er die Anfrage an.
11. Neue Profilinformationen werden separat zur Speicherung angeboten.

### Modelle und Tools

- Modelle: `CLOUD_REASONING` mit minimiertem Kontext; lokal für Profildaten
- Tools: `search_verified_health_information`, `find_contact_point`, `request_callback`, `propose_profile_fact`, `save_confirmed_profile_fact`
- RAG: `care_knowledge`

### Bestätigung

Erforderlich für:

- Rückruf,
- Speicherung neuer Profilinformationen,
- Übertragung personenbezogener Angaben.

### Ereignisse

- `intent.care_guidance.detected`
- `care.role.clarified`
- `care.needs.collected`
- `care.knowledge.retrieved`
- `care.next_steps.created`
- `action.confirmation.requested`
- `callback.requested`

### Fehlerfälle

- Die Rolle bleibt unklar.
- Eine Zustimmung der betroffenen Person wäre notwendig.
- Die Wissensbasis enthält keine passende Information.
- Der Rückrufservice ist nicht erreichbar.
- Angaben deuten auf akute Gefahr hin.

### Akzeptanzkriterien

- **Gegeben** eine frei beschriebene Pflegesituation, **wenn** Angaben fehlen, **dann** stellt der Agent nur relevante Rückfragen.
- **Gegeben** eine angehörige Person, **wenn** Rechte erklärt werden, **dann** unterscheidet der Agent eigene Beratung und Handlungen für die pflegebedürftige Person.
- **Gegeben** eine komplexe Situation, **wenn** die Antwort entsteht, **dann** trennt sie Informationen, offene Fragen und nächste Schritte.
- **Gegeben** eine mögliche akute Gefahr, **wenn** der Sicherheitsknoten sie erkennt, **dann** startet der Krisenpfad.
- **Gegeben** ein Rückrufangebot, **wenn** keine Bestätigung vorliegt, **dann** wird keine Anfrage angelegt.
- **Gegeben** eine neue Profilinformation, **wenn** keine Zustimmung vorliegt, **dann** wird sie nicht dauerhaft gespeichert.
- **Gegeben** einen Ausfall, **wenn** die Rückrufanlage scheitert, **dann** behauptet der Agent keine erfolgreiche Kontaktaufnahme.

---

## Story 7: Stammdaten ändern

### User Story

> Als versicherte Person möchte ich meine gespeicherten Stammdaten im Chat prüfen und ändern, damit die fiktive Krankenkasse aktuelle Angaben verwendet.

### Umfang

Der Prototyp unterstützt:

- Adresse,
- Geschlechtseintrag,
- Versicherungsstatus.

Für jedes Feld gelten eigene Regeln. Der Agent darf die fachliche Bedeutung eines Status nicht erfinden.

### Vorbedingungen

- Ein fiktives Profil ist ausgewählt.
- Die aktuellen Stammdaten liegen in PostgreSQL vor.
- Jedes Feld besitzt ein Pydantic-Schema.
- Das Profil darf nur eigene Daten ändern.

### Hauptablauf

1. Die Person beschreibt die Änderung.
2. Der Teilgraph ermittelt Feld und neuen Wert.
3. `get_insured_profile` liest den aktuellen Wert.
4. `validate_master_data_change` prüft Format und Regeln.
5. Bei fehlenden Angaben stellt der Agent eine Rückfrage.
6. Der Agent zeigt Feld, bisherigen Wert, neuen Wert und Wirkung.
7. LangGraph pausiert.
8. Die Person bestätigt oder lehnt ab.
9. `update_master_data` schreibt Änderung und Outbox-Eintrag atomar.
10. Das Tool liefert den gespeicherten Stand.
11. Der Agent bestätigt nur das Tool-Ergebnis.

### Modelle und Tools

- Modell: `LOCAL_PRIVATE`
- Tools: `get_insured_profile`, `validate_master_data_change`, `update_master_data`
- Kein Cloud-Modell erhält vollständige Stammdaten.

### Bestätigung

Jede Änderung benötigt eine eigene Bestätigung.

### Ereignisse

- `intent.master_data_change.detected`
- `master_data.current.loaded`
- `master_data.validation.completed`
- `action.confirmation.requested`
- `action.confirmation.granted`
- `master_data.change.requested`
- `master_data.changed`

### Fehlerfälle

- Die Adresse ist unvollständig.
- Der neue Wert entspricht dem vorhandenen Wert.
- Der Status darf nicht direkt geändert werden.
- Die Person greift auf ein anderes Profil zu.
- Die Transaktion schlägt fehl.
- Die Outbox kann nicht geschrieben werden.
- Eine Anfrage wird erneut übermittelt.

### Akzeptanzkriterien

- **Gegeben** eine vollständige Adresse, **wenn** die Validierung erfolgreich ist, **dann** zeigt der Agent den Vorher-Nachher-Vergleich.
- **Gegeben** eine unvollständige Adresse, **wenn** die Validierung fehlschlägt, **dann** benennt der Agent die fehlenden Angaben.
- **Gegeben** eine gültige Änderung, **wenn** keine Bestätigung vorliegt, **dann** bleibt PostgreSQL unverändert.
- **Gegeben** eine Bestätigung, **wenn** die Transaktion erfolgreich ist, **dann** werden Stammdaten und Outbox-Eintrag atomar gespeichert.
- **Gegeben** eine fehlgeschlagene Outbox-Speicherung, **wenn** die Transaktion zurückgesetzt wird, **dann** bleiben die Stammdaten unverändert.
- **Gegeben** denselben `idempotency_key`, **wenn** die Anfrage erneut eintrifft, **dann** erfolgt keine zweite Änderung.
- **Gegeben** einen unzulässigen Statuswechsel, **wenn** die Person ihn verlangt, **dann** erklärt der Agent den nächsten Schritt und ändert den Status nicht.
- **Gegeben** eine erfolgreiche Änderung, **wenn** Kafbat UI geprüft wird, **dann** sind Eingabe, Validierung, Bestätigung sowie Vorher- und Nachher-Zustand nachvollziehbar.

---

## 11. Bewusste Begrenzungen

Der Prototyp umfasst nicht:

- produktive Authentifizierung,
- echte Versichertendaten,
- echte Terminbuchungen,
- echte Fallbearbeitung,
- eine vollständige DSGVO- oder SGB-Konformitätszusage,
- hochverfügbare Cluster,
- Autoskalierung,
- produktive Rollen- und Rechteverwaltung,
- medizinische Diagnose oder Behandlung,
- autonome Datenänderungen ohne Bestätigung,
- produktionsreifes Cloud-Deployment.

Die Architektur hält einen späteren Cloud-Pfad offen. Die Drei-Wochen-Umsetzung konzentriert sich auf einen stabilen lokalen Prototyp.

---

## 12. Referenzen

- [Turing College: AI Engineering Kurs](https://www.turingcollege.com/de/ai-engineering-kurs)
- [LangGraph: Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph: Subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs)
- [LangGraph: Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [OpenAI API: Function Calling](https://developers.openai.com/api/docs/guides/function-calling)
- [Ollama: OpenAI Compatibility](https://docs.ollama.com/api/openai-compatibility)
- [Docker Compose: Startreihenfolge](https://docs.docker.com/compose/how-tos/startup-order/)
- [G-BA: Qualitätsberichte der Krankenhäuser](https://www.g-ba.de/themen/qualitaetssicherung/datenerhebung-zur-qualitaetssicherung/datenerhebung-qualitaetsbericht/)
- [BMG: Pflegeberatung](https://www.bundesgesundheitsministerium.de/themen/pflege/online-ratgeber-pflege/pflegeberatung)
- [BMG: Beschwerden über Kranken- oder Pflegeversicherung](https://www.bundesgesundheitsministerium.de/service/buergertelefon/beschwerden-ueber-die-kranken-oder-pflegeversicherung)
- [Brainstorming Skill von obra/superpowers](https://github.com/obra/superpowers/blob/main/skills/brainstorming/SKILL.md)
- [ASD-STE100 Skill von danyuchn](https://github.com/danyuchn/asd-ste100-skill)
