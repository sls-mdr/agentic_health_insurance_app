# Gesamtspezifikation: Agentische Krankenkassen-App als Schulungsprototyp

**Version:** 2.0  
**Status:** Überarbeiteter Entwurf  
**Datum:** 30. Oktober 2026  
**Projektziel:** Lauffähiger Prototyp in vier Phasen. Phase 1 erfüllt das Sprint-2-Projekt des Kurses vollständig.  
**Kontext:** Schulungsprojekt zu LangChain, LangGraph, RAG, Function Calling und ereignisgetriebener Architektur

### Änderungen gegenüber Version 1.0

- Vier Phasen ersetzen den Drei-Wochen-Plan. Phase 1 ist das Sprint-2-Projekt „RAG chatbot flow“.
- Alle Sprach- und Embedding-Modelle laufen über die OpenRouter API. Ollama entfällt.
- Die Modellrolle `LOCAL_PRIVATE` heißt jetzt `PRIVATE_DATA`.
- Neu: Kursbezug und Phasen (1.4, 1.5), sichtbare Herkunft (2.7).
- Neu: Eingabevalidierung (4.8), Antwortvertrag, Fortschritt und Kosten (4.10 bis 4.12).
- Neu: Wissensbasis und Ingest (5.6), RAG-Pipeline mit Query Translation (5.7).
- Neu: RAG-Evaluation mit RAGAs (8.6), Querschnitts-Stories (10.0), Mehrsprachigkeit (12), Abdeckung der Sprint-2-Aufgabe (13).
- Phase 1 veröffentlicht Kafka-Ereignisse direkt. Die Transactional Outbox folgt in Phase 2.

> **Wichtiger Hinweis:** Alle Personen, Gesundheitsdaten, Leistungsdaten, Termine, Bescheide und Vorgänge in diesem Prototyp sind vollständig fiktiv. Der Prototyp bildet keine produktive Krankenkassenanwendung ab. Er stellt keine Diagnose, gibt keine individuelle Behandlungsempfehlung und ersetzt keine medizinische, pflegerische oder rechtliche Beratung.

---

## 1. Ziel und Umfang

Der Prototyp bietet fiktiven Versicherten ein Chat-Interface. Die Person startet jeden Prozess in natürlicher Sprache. Ein zentraler LangGraph erkennt das Anliegen und startet einen spezialisierten Teilgraphen.

Der Prototyp soll vor allem zeigen:

- LangChain und LangGraph,
- einen Hauptgraphen mit fachlichen Teilgraphen,
- mehrere Sprachmodelle über die OpenRouter API,
- use-case-abhängiges Modellrouting,
- OpenAI-kompatibles Function Calling,
- erweitertes RAG mit ChromaDB, Query Translation und Quellenangaben,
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
- Alle Sprach- und Embedding-Modelle werden über die OpenRouter API angesprochen.
- LangChain nutzt OpenRouter über die OpenAI-kompatible Schnittstelle.
- Alle Modellzugriffe laufen durch eine gemeinsame Modellabstraktion.

### 1.2 Prioritäten

Die Auswahl und Umsetzung folgt dieser Reihenfolge:

1. vollständige Erfüllung des Sprint-2-Projekts in Phase 1,
2. technische Vielfalt,
3. fachliche Glaubwürdigkeit,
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

### 1.4 Kursbezug: Sprint-2-Projekt

Das Sprint-2-Projekt „RAG chatbot flow: vector retrieval, LLM reasoning and tool calling“ verlangt:

- erweitertes RAG mit Query Translation und strukturiertem Retrieval,
- eine Wissensbasis mit Embeddings, Chunking und Similarity Search,
- mindestens drei domänenspezifische Tools,
- domänenspezifische Prompts und Sicherheitsmaßnahmen,
- LangChain mit OpenRouter,
- Fehlerbehandlung und Eingabevalidierung,
- eine Oberfläche mit Quellen, Tool-Ergebnissen und Fortschrittsanzeige.

Für die volle Punktzahl sind zusätzlich mindestens zwei mittlere und eine schwere optionale Aufgabe nötig. Phase 1 erfüllt alle diese Anforderungen. Abschnitt 13 zeigt die Abdeckung im Detail.

### 1.5 Phasen

| Phase | Ziel | Use Cases | Neue Technik |
|---|---|---|---|
| 1 | Sprint-2-Projekt vollständig erfüllen | 1, 5, 6 | gesamter Stack, RAG-Pipeline, Query Translation, Tools, transparente Oberfläche, Kafka-Ereignisse, RAGAs |
| 2 | Datenänderungen absichern | 7, Profilgedächtnis | Transactional Outbox, Idempotenz |
| 3 | Microservices und Beratung | 2, 3, 4 | Termin-Service, Krankenhaus-Service, vollständiger Krisenpfad |
| 4 | Ausbau | alle | Mehrsprachigkeit, Hybrid Search, Tools als MCP-Server |

Jede Phase endet mit einem lauffähigen Stand. Eine spätere Phase baut auf der vorherigen auf. Sie ersetzt keine Technik.

Phase 1 setzt den vollständigen Technik-Stack auf: Streamlit, FastAPI, LangChain, LangGraph, ChromaDB, PostgreSQL, Kafka und Kafbat UI.

---

## 2. Leitprinzipien

### 2.1 Eine Chat-Oberfläche

Alle sieben Prozesse beginnen im selben Chat. Die versicherte Person muss keine technische Funktion auswählen. Sie beschreibt ihr Anliegen in natürlicher Sprache.

### 2.2 Tools liefern Fakten

Tools liefern strukturierte Fakten. Sie verfassen keine fertige Kundenantwort. Der Agent formuliert aus den Tool-Ergebnissen eine verständliche Textantwort.

Die Oberfläche zeigt neben der Textantwort auch die Fakten. Die Person sieht die verwendeten Quellen und die Tool-Ergebnisse. So kann sie jede Aussage nachprüfen.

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

### 2.7 Sichtbare Herkunft

Jede fachliche Aussage nennt ihre Herkunft. Eine Aussage stammt entweder aus einem Tool-Ergebnis oder aus einer Quelle der Wissensbasis. Der Agent kennzeichnet Aussagen ohne Beleg als allgemeine Einordnung.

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

    POLICY --> OR[OpenRouter API]
    OR --> M1[PRIVATE_DATA]
    OR --> M2[CLOUD_STANDARD]
    OR --> M3[CLOUD_REASONING]

    SG3 --> APPT[Termin-Microservice]
    SG4 --> HOSP[Krankenhausdaten-Microservice]
    HOSP --> EXT[Externe Klinikdaten]

    LG --> PG[(PostgreSQL)]
    LG --> CH[(ChromaDB)]
    LG --> RAG[RAG-Teilgraph mit Query Translation]
    RAG --> CH
    RAG --> EMB[Embeddings über OpenRouter]

    API --> OUTBOX[(Transactional Outbox)]
    APPT --> OUTBOX
    HOSP --> OUTBOX
    OUTBOX --> KAFKA[Kafka]
    API -. Phase 1 direkt .-> KAFKA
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
- Anzeige verständlicher Textantworten,
- Anzeige der verwendeten Quellen mit Nummer, Titel, Ausschnitt und Link,
- Anzeige der Tool-Ergebnisse als Tabelle oder strukturierte Ansicht,
- Fortschrittsanzeige, während der Graph arbeitet,
- Visualisierung des RAG-Ablaufs,
- Anzeige von Token-Verbrauch und Kosten,
- Hilfe mit Beispielsätzen je Use Case,
- Export des Gesprächs als JSON und Markdown.

Streamlit erhält keinen direkten Datenbankzugriff. Streamlit führt keine fachlichen Tools aus.

### 3.2 FastAPI und LangGraph

FastAPI stellt die Schnittstelle zwischen Streamlit und dem Agentensystem bereit.

Der Hauptgraph übernimmt:

1. Sitzung und Testprofil laden.
2. Nachricht als Ereignis erfassen.
3. Eingabe validieren und auf Sicherheitsrisiken prüfen.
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
| `PRIVATE_DATA` | OpenRouter, nur Endpunkte mit Zero Data Retention | Leistungsdaten, Bescheiddaten, Stammdaten, einfache Klassifikation |
| `CLOUD_STANDARD` | OpenRouter, Standardmodell | allgemeine RAG-Antworten, Query Translation und sprachliche Aufbereitung |
| `CLOUD_REASONING` | OpenRouter, Reasoning-Modell | komplexe Versorgungs- und Pflegefragen, mehrstufige Abwägungen |

Alle Rollen verwenden `ChatOpenAI` aus LangChain. Die `base_url` ist `https://openrouter.ai/api/v1`. Die Anwendung spricht OpenRouter über Chat Completions an. Die konkreten Modellnamen stehen in der Konfiguration. Der Evaluationssatz aus 8.5 wählt sie aus.

Die drei Rollen verwenden unterschiedliche Modelle. Damit erfüllt der Prototyp die Multi-Model-Anforderung über einen einzigen Zugang.

Eine zentrale `ModelRegistry` definiert je Modell:

- Anbieter,
- Modellname,
- `base_url`,
- OpenRouter-Provider-Präferenzen,
- API-Schlüssel aus Umgebungsvariablen,
- unterstützte Fähigkeiten,
- erlaubte Datenklasse,
- Function Calling,
- strikte Schemas,
- Reasoning-Konfiguration,
- Timeout und Wiederholungen.

### 4.6 Datenschutz-Route über OpenRouter

Die Rolle `PRIVATE_DATA` ersetzt das lokale Modell aus Version 1.0. Sie verarbeitet Daten mit Personenbezug.

Jede Anfrage dieser Rolle sendet Provider-Präferenzen an OpenRouter:

```json
"provider": {
  "zdr": true,
  "data_collection": "deny"
}
```

- `zdr: true` leitet die Anfrage nur an Endpunkte mit Zero Data Retention.
- `data_collection: "deny"` schließt Anbieter aus, die Daten speichern und für Training verwenden können.
- Die Einstellung betrifft nur die Datenhaltung beim Modellanbieter. Eigene Logs und Kafka-Ereignisse regelt Abschnitt 6.4.
- Der Cloud-Datenfilter aus 4.7 gilt zusätzlich für alle Rollen.

Alle Daten im Prototyp sind fiktiv. Die Route zeigt trotzdem, wie eine echte Anwendung personenbezogene Daten schützen würde.

Ein fester Evaluationssatz wählt die Modelle aus. Kriterien sind Tool-Auswahl, gültige Argumente, deutsche Sprachqualität, Antwortzeit und Kosten.

### 4.7 Cloud-Datenfilter

Vor jedem externen Modellaufruf erstellt ein deterministischer Python-Knoten ein neues Datenobjekt. Er übernimmt nur erlaubte Felder.

Beispiele:

- Das Krankenhausmodell erhält Region und Behandlungsbereich. Es erhält keine vollständige Leistungshistorie.
- Der Terminagent erhält Fachgebiet, Startpunkte und Mobilitätsoptionen. Frühere Arztkontakte werden nur bei erlaubter Policy übermittelt.
- Das Reasoning-Modell für ein Hilfegesuch erhält die notwendige Situationsbeschreibung. Es erhält keine Versichertennummer.
- Der Leistungsnachweis verwendet ausschließlich die Route `PRIVATE_DATA`.

### 4.8 Sicherheitsknoten

Der Sicherheitsknoten läuft vor dem fachlichen Router. Er prüft:

- Hinweise auf akute Gefahr,
- Versuche, fremde Profile abzurufen,
- Prompt-Injection-Muster,
- unzulässige Tool-Anforderungen,
- nicht erlaubte Datenweitergabe.

Bei einer möglichen akuten Gefahr startet der Graph einen festen Krisenpfad. Ein Reasoning-Modell darf den Ton unterstützen. Es darf den Krisenpfad nicht abschalten.

In Phase 1 prüft der Sicherheitsknoten Prompt Injection, fremde Profile, unzulässige Tool-Anforderungen und einfache Krisensignale. Bei einem Krisensignal zeigt er einen festen, geprüften Text mit Anlaufstellen. Phase 3 erweitert ihn zum vollständigen Krisenpfad der Versorgungsberatung.

#### Eingabevalidierung

Vor dem Sicherheitsknoten prüft ein Pydantic-Modell `ChatInput` jede Nachricht:

- Die Nachricht ist nicht leer.
- Die Nachricht hat höchstens 2.000 Zeichen.
- Der Knoten entfernt Steuerzeichen.
- Die Profil-ID gehört zur aktuellen Sitzung.
- Ein hochgeladener Bescheid ist eine PDF- oder Textdatei mit höchstens 5 MB.

Eine ungültige Eingabe erreicht kein Modell. Die Person erhält eine klare Meldung, was sie ändern muss. Das System veröffentlicht `input.validation.failed`.

### 4.9 Fehlerverhalten

- Ein ungültiger Tool Call wird einmal mit einer klaren Korrekturanweisung zurückgegeben.
- Der zweite ungültige Versuch beendet den Vorgang kontrolliert.
- Ein Timeout erzeugt keine automatische Datenänderung.
- Ein externer Ausfall führt nicht zu unbemerkten Ersatzdaten.
- Eine schreibende Aktion schlägt geschlossen fehl, wenn der Audit-Auftrag nicht gesichert werden kann.
- Technische Details erscheinen in Audit und Logs. Sie erscheinen nicht ungefiltert im Kundenchat.

### 4.10 Antwortvertrag

FastAPI liefert jede Antwort als strukturiertes Objekt:

```python
class ChatResponse(BaseModel):
    answer: str                       # Textantwort mit Quellenmarken wie [1]
    sources: list[Source]             # Nummer, Titel, URL, Ausschnitt, Score, Stand
    tool_results: list[ToolResult]    # Tool-Name, Status, strukturierte Fakten
    steps: list[GraphStep]            # Knoten, Status, Dauer, RAG-Zwischenschritte
    usage: Usage | None               # Tokens und Kosten je Modellaufruf
    pending_confirmation: Confirmation | None
```

Der Agent setzt Quellenmarken nur für Quellen aus `sources`. Ein Python-Knoten prüft vor dem Versand, dass jede Marke auf eine vorhandene Quelle zeigt.

### 4.11 Fortschritt und Streaming

- LangGraph liefert Zwischenstände über `stream(stream_mode="updates")`.
- FastAPI reicht die Zwischenstände als NDJSON-Stream an Streamlit weiter.
- Streamlit zeigt sie in `st.status` an, zum Beispiel „Frage wird umformuliert“ oder „Quellen werden gesucht“.
- Die Visualisierung des RAG-Ablaufs nutzt dieselben Zwischenstände.

### 4.12 Kosten, Rate Limiting und Schlüssel

- OpenRouter liefert in jeder Antwort ein `usage`-Objekt mit Tokens und Kosten.
- Die Anwendung speichert die Werte je Modellaufruf und veröffentlicht `model.usage.recorded`.
- Streamlit zeigt die Kosten je Nachricht und als Summe der Sitzung.
- FastAPI begrenzt Anfragen je Sitzung mit einem Token-Bucket. Der Grenzwert steht in der Konfiguration.
- Der OpenRouter-Schlüssel kommt über `pydantic-settings` aus einer `.env`-Datei. Er erscheint nie in Logs, Kafka oder der Oberfläche.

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
| `glossary` | Fachbegriffe mit Erklärungen, ab Phase 4 mehrsprachig |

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

### 5.6 Wissensbasis und Ingest

Ein reproduzierbares Skript `infra/seed/ingest_knowledge.py` füllt die Fach-Collections. Der `migration`-Dienst startet es.

**Quellen**

| Collection | Quellen | Phase |
|---|---|---|
| `legal_knowledge` | Paragraphen aus SGB V, SGB X, SGB XI und SGG von gesetze-im-internet.de, BMG-Informationen zu Beschwerden, eigene fiktive Merkblätter | 1 |
| `care_knowledge` | BMG-Informationen zu Pflege und Pflegeberatung, eigene fiktive Merkblätter | 1 |
| `health_knowledge` | geprüfte öffentliche Gesundheitsinformationen | 3 |
| `glossary` | eigene Begriffserklärungen | 4 |

Jede Quelle liegt als Datei unter `knowledge/<collection>/`. Eine Begleitdatei nennt URL, Titel und Stand. Das Skript lädt zur Laufzeit keine Inhalte aus dem Internet.

**Chunking**

- Rechtstexte trennt das Skript an Paragraphen und Absätzen. Ein Chunk enthält einen Absatz und die Paragraphenüberschrift.
- Andere Texte trennt `RecursiveCharacterTextSplitter` mit ungefähr 800 Zeichen und 100 Zeichen Überlappung.
- RAGAs prüft die Werte. Das README begründet die gewählte Strategie.

**Metadaten je Chunk**

```text
chunk_id, collection, source, url, title, section, as_of, lang, doc_type, embedding_model
```

**Embeddings**

- Das Embedding-Modell läuft über den Embedding-Endpunkt von OpenRouter.
- LangChain nutzt dafür `OpenAIEmbeddings` mit der OpenRouter-Adresse.
- Das Modell muss mehrsprachig sein. Deutsche Quellen sollen auch über Fragen in anderen Sprachen auffindbar sein.
- Startkandidat ist `openai/text-embedding-3-small`. Der Evaluationssatz entscheidet.
- Ein Wechsel des Embedding-Modells erfordert einen neuen Ingest. Jeder Chunk speichert deshalb den Modellnamen.

### 5.7 RAG-Pipeline mit Query Translation

Die RAG-Pipeline ist ein eigener Teilgraph. Die Use Cases 2, 5 und 6 rufen ihn auf.

```mermaid
flowchart LR
    Q[Frage] --> C[contextualize]
    C --> T[translate_query]
    T --> R[retrieve]
    R --> F[fuse_and_dedupe]
    F --> G{grade_context}
    G -- ausreichend --> A[answer_with_citations]
    G -- nicht ausreichend --> N[Rückfrage oder ehrlicher Hinweis]
```

| Knoten | Aufgabe | Technik |
|---|---|---|
| `contextualize` | Schreibt eine Folgefrage mit dem Chatverlauf in eine eigenständige Frage um. | LangChain, `CLOUD_STANDARD` |
| `translate_query` | Erzeugt drei Suchvarianten. Für Rechtsfragen erzeugt er zusätzlich eine allgemeinere Step-back-Frage. | LangChain, strukturierte Ausgabe |
| `retrieve` | Sucht je Variante in der passenden Collection. Er filtert nach `collection`, `doc_type` und `lang`. | ChromaDB, Metadatenfilter |
| `fuse_and_dedupe` | Führt die Treffer mit Reciprocal Rank Fusion zusammen und entfernt Duplikate. | Python |
| `grade_context` | Prüft, ob die Treffer die Frage beantworten. | Score-Schwelle und LLM |
| `answer_with_citations` | Formuliert die Antwort mit Quellenmarken. | LangChain, Rolle des Use Cases |

- Jeder Knoten veröffentlicht ein Ereignis, zum Beispiel `rag.query.rewritten` und `rag.retrieval.completed`.
- Die Zwischenstände erscheinen in der Visualisierung des RAG-Ablaufs.
- Phase 4 ergänzt eine Hybrid Search mit BM25 und `EnsembleRetriever`.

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

Neue Ereignistypen ab Phase 1:

- `input.validation.failed`
- `rag.query.rewritten`
- `rag.retrieval.completed`
- `rag.context.graded`
- `model.usage.recorded`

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

Ab Phase 2 verwenden schreibende Aktionen eine Transactional Outbox.

In Phase 1 gibt es nur einfache schreibende Aktionen: Rückrufanfrage und Speicherung eines Widerspruchsentwurfs. Ein Producer veröffentlicht die Ereignisse direkt. Der Dienst veröffentlicht das Ereignis vor dem Commit. Schlägt die Veröffentlichung fehl, setzt er die Transaktion zurück. Dieses Vorgehen ist einfacher, aber nicht vollständig atomar. Phase 2 ersetzt es durch die Outbox.

Ablauf mit Outbox ab Phase 2:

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
| `outbox-worker` | Veröffentlichung gesicherter Audit-Ereignisse, ab Phase 2 |
| `appointment-service` | Arztsuche, Fahrtzeiten und Terminbuchung, ab Phase 3 |
| `hospital-service` | Live-Abruf und Normalisierung von Krankenhausdaten, ab Phase 3 |
| `postgres` | Fachliche Daten und LangGraph-Checkpoints |
| `chromadb` | RAG und semantisches Gedächtnis |
| `kafka` | Ereignisprotokoll |
| `kafbat-ui` | Interne Sicht auf Ereignisse |
| `migration` | Datenbankschema, Seed-Daten und Ingest der Wissensbasis |

Alle Modelle laufen über OpenRouter. Es gibt keinen lokalen Modellserver.

### 7.2 Betriebsprofile

#### `local`

- startet Daten- und Anwendungsdienste lokal,
- ruft Modelle über OpenRouter auf,
- verwendet je Use Case nur die freigegebenen Modellrollen.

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
- Der Orchestrator prüft beim Start, ob OpenRouter erreichbar ist und der Schlüssel gilt.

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
  rag/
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
  rag_evaluation/

knowledge/
  legal_knowledge/
  care_knowledge/
  health_knowledge/
  glossary/

locales/
  de.json
  en.json

infra/
  compose/
  migrations/
  seed/
```

### 7.5 Technische Grundsätze

- Python 3.13 für alle selbst entwickelten Dienste
- `pyproject.toml` als Projektkonfiguration
- Laufzeitkonfiguration über `pydantic-settings` und `.env`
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
- Chunking und Metadaten
- Eingabevalidierung
- Prüfung der Quellenmarken
- Reciprocal Rank Fusion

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
- OpenRouter über die OpenAI-kompatible API
- Ingest in ChromaDB mit OpenRouter-Embeddings
- LangGraph-Checkpointer und Wiederaufnahme

### 8.5 Modelltests

Ein fester Evaluationssatz prüft:

- korrekte Tool-Auswahl,
- gültige Argumente,
- keine erfundenen Fakten,
- verständliche deutsche Antworten,
- keine unerlaubte Datenweitergabe,
- angemessene Rückfragen,
- Antwortzeit,
- Kosten je Antwort.

### 8.6 RAG-Evaluation mit RAGAs

Ein fester Testsatz enthält in Phase 1 mindestens 30 Fragen je Collection. Jede Frage hat eine Referenzantwort und die erwarteten Quellen.

RAGAs misst:

- Faithfulness: Die Antwort stützt sich nur auf den gefundenen Kontext.
- Answer Relevancy: Die Antwort passt zur Frage.
- Context Precision: Die gefundenen Chunks sind relevant.
- Context Recall: Der Kontext enthält die nötigen Informationen.

Das Bewertungsmodell läuft über OpenRouter. Die Evaluation vergleicht mindestens zwei Varianten: mit und ohne Query Translation. Die Ergebnisse stehen im README.

### 8.7 End-to-End-Tests

Jede Story erhält:

- einen erfolgreichen Hauptablauf,
- einen Ablehnungs- oder Fehlerfall.

Gesamttests prüfen zusätzlich:

- Profilwechsel trennt Sitzungen.
- Wiederholte Bestätigung erzeugt keine doppelte Aktion.
- Ein Microservice-Ausfall blockiert keine unabhängigen Use Cases.
- Nicht erlaubte Cloud-Daten werden entfernt.
- Jede Änderung ist über Kafka zur Eingabe zurückverfolgbar.

### 8.8 Definition of Done

Eine Story gilt als umgesetzt, wenn:

- natürliche Sprache den Prozess startet,
- der richtige Teilgraph aktiv wird,
- Tools strukturierte Verträge verwenden,
- die ModelPolicy technisch geprüft wird,
- Außenwirkungen eine Bestätigung benötigen,
- das Tool keine Fakten erfindet,
- eine verständliche Textantwort erscheint,
- Quellen und Tool-Ergebnisse in der Oberfläche sichtbar sind,
- notwendige Kafka-Ereignisse vorhanden sind,
- Haupt- und Fehlerfall getestet sind,
- ein reproduzierbares Demoprofil existiert.

---

## 9. Phasenplan

### Phase 1: Sprint-2-Projekt (Priorität)

**Ziel:** Phase 1 erfüllt alle Kernanforderungen des Sprint-2-Projekts. Sie erfüllt zusätzlich mindestens zwei mittlere und eine schwere optionale Aufgabe.

**Schritte in dieser Reihenfolge:**

1. Fundament
   - Repository und Python-3.13-Projekt anlegen
   - Docker Compose mit PostgreSQL, ChromaDB, Kafka und Kafbat UI erstellen
   - FastAPI und Streamlit verbinden
   - 50 Profile und Fachdaten erzeugen
   - ModelRegistry und ModelPolicy mit OpenRouter implementieren
   - Hauptgraph mit Checkpointer, Eingabevalidierung und Sicherheitsknoten erstellen
   - Ereignisumschlag und Kafka-Producer implementieren
2. RAG-Grundlage
   - Quellen für `legal_knowledge` und `care_knowledge` sammeln
   - Ingest-Skript mit Chunking, Metadaten und OpenRouter-Embeddings schreiben
   - RAG-Teilgraph mit Query Translation umsetzen
3. Use Case 6: Pflege-Lotse
4. Use Case 5: Bescheid erklären und Widerspruch vorbereiten
5. Use Case 1: Leistungsnachweis
6. Oberfläche
   - Antwortvertrag nach 4.10
   - Quellen, Tool-Ergebnisse, Fortschritt und RAG-Visualisierung
   - Kosten, Hilfe und Export
7. Qualität
   - Graph-, Integrations- und End-to-End-Tests der drei Use Cases
   - RAGAs-Evaluation mit und ohne Query Translation
   - Rate Limiting
8. Abgabe
   - README mit Architektur, Chunking-Begründung, Evaluationsergebnissen, Grenzen und Verbesserungsideen
   - Demo-Reset und Vorführskript

**Abnahme:** Eine Person fragt im Chat zu ihrer Pflegesituation, zu einem Bescheid und zu ihren Leistungen. Die Oberfläche zeigt Quellen, Tool-Ergebnisse, Fortschritt und Kosten. Kafbat UI zeigt die Ereigniskette. Das README enthält die RAGAs-Ergebnisse.

### Phase 2: Datenänderungen absichern

- Transactional Outbox und Outbox-Worker umsetzen
- Idempotenzmuster vereinheitlichen
- Use Case 7: Stammdaten ändern
- Profilgedächtnis mit Zustimmung umsetzen

**Abnahme:** Eine Person ändert eine Adresse und speichert ein Profilmerkmal. Ein Ausfall von Kafka verliert kein Ereignis.

### Phase 3: Microservices und Beratung

- Termin-Microservice und Use Case 3
- Krankenhausdaten-Service und Use Case 4
- Use Case 2 mit vollständigem Krisenpfad
- `health_knowledge` befüllen
- Contract-Tests der Microservices

**Abnahme:** Eine Person bucht einen Termin und vergleicht Krankenhäuser. Alle sieben Demoabläufe funktionieren nach einem vollständigen Reset.

**Frühe Prüfung:** Vor Phase 3 klärt das Team, wie die Krankenhausdaten abrufbar sind. Ohne verlässliche Quelle wird Use Case 4 umgeplant.

### Phase 4: Ausbau

- Mehrsprachigkeit nach Abschnitt 12
- Hybrid Search mit BM25 und `EnsembleRetriever`
- Termin- und Krankenhaus-Service zusätzlich als MCP-Server
- Glossar-Collection

**Abnahme:** Eine Person stellt eine Frage auf Englisch und erhält eine Antwort auf Englisch mit deutschen Quellen.

---

# 10. Umsetzungsbereite User Stories

## 10.0 Querschnitts-Stories

### Q1: Transparente Antwort (Phase 1)

> Als versicherte Person möchte ich sehen, worauf eine Antwort beruht, damit ich ihr vertrauen und sie prüfen kann.

- **Gegeben** eine Antwort mit Wissen aus RAG, **wenn** sie erscheint, **dann** zeigt die Oberfläche jede genannte Quelle mit Nummer, Titel, Ausschnitt und Link.
- **Gegeben** ein Tool-Aufruf, **wenn** die Antwort erscheint, **dann** zeigt die Oberfläche das strukturierte Tool-Ergebnis.
- **Gegeben** eine laufende Anfrage, **wenn** der Graph arbeitet, **dann** zeigt die Oberfläche den aktuellen Schritt.
- **Gegeben** eine Quellenmarke ohne passende Quelle, **wenn** der Prüfknoten sie findet, **dann** entfernt er die Marke und protokolliert den Fehler.
- **Gegeben** eine beendete Antwort, **wenn** die Person die Details öffnet, **dann** sieht sie Tokens und Kosten.

### Q2: RAG mit Query Translation (Phase 1)

> Als versicherte Person möchte ich auch mit unklaren oder umgangssprachlichen Fragen passende Informationen finden.

- **Gegeben** eine Folgefrage wie „Und wie lange habe ich dafür Zeit?“, **wenn** der RAG-Teilgraph startet, **dann** schreibt `contextualize` sie mit dem Chatverlauf in eine eigenständige Frage um.
- **Gegeben** eine eigenständige Frage, **wenn** `translate_query` läuft, **dann** entstehen mindestens drei Suchvarianten.
- **Gegeben** keine ausreichenden Treffer, **wenn** `grade_context` sie bewertet, **dann** stellt der Agent eine Rückfrage oder sagt ehrlich, dass er keine Quelle hat.
- **Gegeben** ein abgeschlossener Abruf, **wenn** die Person die RAG-Visualisierung öffnet, **dann** sieht sie Originalfrage, Suchvarianten und Treffer mit Score.

### Q3: Eingabevalidierung (Phase 1)

> Als Betreiber möchte ich ungültige Eingaben früh abfangen, damit kein Modell sie verarbeitet.

- **Gegeben** eine leere oder zu lange Nachricht, **wenn** die Person sie sendet, **dann** erhält sie eine klare Meldung und kein Modell wird aufgerufen.
- **Gegeben** eine fremde Profil-ID, **wenn** die Anfrage eintrifft, **dann** lehnt das System sie ab und veröffentlicht ein Sicherheitsereignis.
- **Gegeben** eine Datei mit falschem Typ oder über 5 MB, **wenn** die Person sie hochlädt, **dann** lehnt das System sie ab.

### Q4: Mehrsprachige Nutzung (Phase 4)

> Als versicherte Person mit einer anderen Sprache möchte ich die App in meiner Sprache nutzen.

- **Gegeben** die Sprache Englisch, **wenn** die Person fragt, **dann** antwortet der Agent auf Englisch.
- **Gegeben** deutsche Quellen, **wenn** die Antwort auf Englisch erscheint, **dann** nennt sie die Quellen und weist auf deren Sprache hin.
- **Gegeben** eine Bestätigungsfrage oder ein Krisentext, **wenn** er erscheint, **dann** stammt er aus einer geprüften Vorlage in der Zielsprache.

---

## Story 1: Leistungsnachweis anzeigen (Phase 1)

### User Story

> Als versicherte Person möchte ich meine gespeicherten Behandlungen, Diagnosen und Leistungen über einen frei gewählten Zeitraum abrufen, damit ich einen verständlichen Überblick über meine Leistungsdaten erhalte.

### Vorbedingungen

- Ein fiktives Profil ist ausgewählt.
- Für das Profil liegen Leistungsdaten in PostgreSQL vor.
- Die Route `PRIVATE_DATA` ist über OpenRouter erreichbar.
- Der Use Case ist ausschließlich für die eigenen Daten freigegeben.

### Hauptablauf

1. Die Person fragt in natürlicher Sprache nach ihrem Leistungsnachweis.
2. Der Teilgraph klärt bei Bedarf Zeitraum und Detailgrad.
3. `get_benefit_history` liest die Daten aus PostgreSQL.
4. Ein Python-Knoten gruppiert die Ergebnisse.
5. Das Modell der Route `PRIVATE_DATA` formuliert eine verständliche Textantwort.
6. Die Oberfläche zeigt die gruppierten Leistungen zusätzlich als Tabelle.
7. Der Agent bietet allgemeine Begriffserklärungen an.
8. Kafka protokolliert Anfrage, Abruf, Modellroute und Antwort.

### Modelle und Tools

- Modell: `PRIVATE_DATA`
- Tools: `get_benefit_history`, optional `search_verified_health_information`
- Nur die Route `PRIVATE_DATA` erhält Leistungs- oder Diagnosedaten.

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
- `model.private.response.created`
- `assistant.response.sent`

### Fehlerfälle

- Zeitraum fehlt oder ist unklar.
- Es liegen keine Daten vor.
- Die Route `PRIVATE_DATA` ist nicht erreichbar.
- Die Anfrage betrifft ein anderes Profil.
- Eine Diagnose ist nicht eindeutig erklärbar.

### Akzeptanzkriterien

- **Gegeben** ein Profil mit Leistungsdaten, **wenn** die Person nach allen Behandlungen fragt, **dann** zeigt das System nur ihre gespeicherten Daten.
- **Gegeben** ein Zeitraum, **wenn** das Tool Daten abruft, **dann** liegen alle Ergebnisse in diesem Zeitraum.
- **Gegeben** ein Zeitraum ohne Daten, **wenn** die Abfrage endet, **dann** erklärt der Agent eindeutig, dass keine Einträge vorliegen.
- **Gegeben** datenschutzkritische Leistungsdaten, **wenn** die Antwort erstellt wird, **dann** verarbeitet nur die Route `PRIVATE_DATA` diese Daten.
- **Gegeben** eine erfolgreiche Antwort, **wenn** Mitarbeitende die Ereignisse prüfen, **dann** können sie den Abruf zur Eingabe zurückverfolgen.
- **Gegeben** einen Modellfehler, **wenn** keine sichere Antwort entsteht, **dann** zeigt das System keine unvollständige oder erfundene Übersicht.
- **Gegeben** eine erfolgreiche Abfrage, **wenn** die Antwort erscheint, **dann** zeigt die Oberfläche die Leistungen auch als Tabelle.

---

## Story 2: Situative Gesundheits- und Versorgungsberatung (Phase 3)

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

- Modelle: `CLOUD_REASONING`; `PRIVATE_DATA` für die Vorprüfung, Python für den Datenfilter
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

## Story 3: Terminbuchungsservice (Phase 3)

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

- Modelle: `PRIVATE_DATA`; optional `CLOUD_STANDARD` mit minimierten Suchparametern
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

## Story 4: Krankenhaus- und Zweitmeinungs-Navigator (Phase 3)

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

- Modelle: `CLOUD_REASONING`; Python für die Filterung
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

## Story 5: Bescheid erklären und Widerspruch vorbereiten (Phase 1)

### User Story

> Als versicherte Person möchte ich einen fiktiven Bescheid verständlich erklären lassen und einen Widerspruch vorbereiten, damit ich mögliche nächste Schritte und Fristen erkenne.

### Vorbedingungen

- Ein fiktiver Bescheid liegt vor.
- Ein Eingangs- oder Bekanntgabedatum ist vorhanden oder kann bestätigt werden.
- Die Collection `legal_knowledge` enthält geprüfte Informationen mit Quelle und Stand.
- Der Prototyp kennzeichnet die Erklärung als allgemeine Unterstützung.

### Hauptablauf

1. Die Person bittet um Erklärung.
2. `extract_notice_content` liest Entscheidung, Begründung, Datum und Rechtsbehelfsbelehrung.
3. Das System zeigt erkannte Kerndaten zur Kontrolle.
4. Die Person korrigiert bei Bedarf Angaben.
5. Der RAG-Teilgraph aus 5.7 formuliert die Frage um und ruft passende Informationen aus `legal_knowledge` ab.
6. Das Modell der Route `PRIVATE_DATA` erklärt den Bescheid mit Quellenmarken.
7. Der Fristenrechner verwendet bestätigte Daten und eine passende Regel.
8. Der Agent weist auf Unsicherheiten hin.
9. Auf Wunsch sammelt er Gründe für einen Widerspruch.
10. Der Agent erzeugt einen Entwurf.
11. Er zeigt Inhalt und verwendete Daten.
12. Erst nach Bestätigung speichert er das Dokument.

### Modelle und Tools

- Modelle: `PRIVATE_DATA`; optional `CLOUD_STANDARD` mit anonymisiertem Text
- Tools: `extract_notice_content`, `search_legal_knowledge`, `calculate_deadline`, `create_objection_draft`
- RAG: `legal_knowledge` über den RAG-Teilgraphen aus 5.7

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
- **Gegeben** personenbezogene Bescheiddaten, **wenn** kein Cloud-Aufruf freigegeben ist, **dann** verarbeitet nur die Route `PRIVATE_DATA` sie.
- **Gegeben** eine erfolgreiche Speicherung, **wenn** das Audit geprüft wird, **dann** führen Dokument und Bestätigung zur Eingabe zurück.
- **Gegeben** eine Erklärung, **wenn** sie erscheint, **dann** zeigt die Oberfläche die verwendeten Quellen und die berechnete Frist mit Rechenweg.

---

## Story 6: Pflege-Lotse für Angehörige (Phase 1)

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
4. Der RAG-Teilgraph aus 5.7 formuliert die Frage um und ruft passende Informationen aus `care_knowledge` ab.
5. Ein Regelknoten erstellt mögliche nächste Schritte.
6. Das Reasoning-Modell formuliert empathisch und verständlich.
7. Der Agent kennzeichnet offene Fragen.
8. Er bietet eine Pflegeberatung oder einen Rückruf an.
9. Er zeigt Kontaktzweck und Daten.
10. Erst nach Bestätigung legt er die Anfrage an.
11. Neue Profilinformationen werden separat zur Speicherung angeboten. Dieser Schritt folgt mit dem Profilgedächtnis in Phase 2.

### Modelle und Tools

- Modelle: `CLOUD_REASONING` mit minimiertem Kontext; `PRIVATE_DATA` für Profildaten
- Tools: `search_verified_health_information`, `find_contact_point`, `request_callback`, `propose_profile_fact`, `save_confirmed_profile_fact`
- RAG: `care_knowledge` über den RAG-Teilgraphen aus 5.7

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
- **Gegeben** eine Antwort mit Fachinformationen, **wenn** sie erscheint, **dann** nennt sie ihre Quellen mit Nummer und Link.

---

## Story 7: Stammdaten ändern (Phase 2)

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

- Modell: `PRIVATE_DATA`
- Tools: `get_insured_profile`, `validate_master_data_change`, `update_master_data`
- Nur die Route `PRIVATE_DATA` erhält vollständige Stammdaten.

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

Die Architektur hält einen späteren Cloud-Pfad offen. Phase 1 konzentriert sich auf einen stabilen lokalen Prototyp, der das Sprint-2-Projekt erfüllt.

Diese optionalen Aufgaben des Sprint-2-Projekts sind bewusst nicht geplant:

- Benutzer-Authentifizierung,
- A/B-Tests verschiedener RAG-Strategien im laufenden Betrieb,
- automatische und Echtzeit-Aktualisierung der Wissensbasis,
- Anbindung eines fremden Remote-MCP-Servers,
- ein Analytics-Dashboard.

---

## 12. Mehrsprachigkeit (Phase 4)

Die interne Verarbeitung ist sprachneutral. Codes, Pydantic-Modelle und Ereignisse hängen nicht von der Sprache der Oberfläche ab. Nur die Ränder des Systems sprechen die Sprache der Person.

**Startsprachen:** Deutsch und Englisch. Weitere Sprachen folgen nach Bedarf.

| Bereich | Umsetzung |
|---|---|
| Sprachwahl | Der Graph-State enthält `locale`. Die Person wählt die Sprache in Streamlit. Ohne Wahl erkennt der Graph sie aus der ersten Nachricht. |
| Oberfläche | Labels und Buttons kommen aus `locales/<locale>.json`. |
| Feste Texte | Bestätigungsfragen, Krisentexte und Hinweise sind geprüfte Vorlagen je Sprache. Kein Modell erzeugt sie frei. |
| Antworten | Die Systemprompts bleiben in einer Sprache. Sie enthalten die Anweisung, in `locale` zu antworten. |
| Retrieval | Das mehrsprachige Embedding-Modell findet deutsche Quellen auch über Fragen in anderen Sprachen. `translate_query` erzeugt zusätzlich eine deutsche Suchvariante. |
| Quellen | Die Quellen bleiben deutsch. Die Antwort weist darauf hin. |
| Fachbegriffe | Begriffe wie „Widerspruch“ oder „Pflegegrad“ bleiben deutsch. Die Collection `glossary` liefert eine Erklärung in der Zielsprache. |
| Formate | Babel formatiert Datum, Fristen und Beträge je Locale. |
| Tests | Der Evaluationssatz enthält Fragen je Sprache. RAGAs bewertet jede Sprache getrennt. |

Krisen-Anlaufstellen bleiben deutsche Angebote. Der feste Krisentext nennt sie in jeder Sprache.

Die Prinzipien der klaren Sprache aus 2.6 helfen auch hier. Kurze, eindeutige Sätze lassen sich zuverlässiger übersetzen.

---

## 13. Abdeckung der Sprint-2-Aufgabe

Legende: ✅ in Phase 1 erfüllt · ⏭ in einer späteren Phase geplant · ❌ nicht geplant

### 13.1 Kernanforderungen

| Anforderung | Status | Abschnitt |
|---|---|---|
| Wissensbasis für die Domäne | ✅ | 5.6 |
| Retrieval mit Embeddings | ✅ | 5.6, 5.7 |
| Chunking-Strategie | ✅ | 5.6 |
| Similarity Search | ✅ | 5.7 |
| Query Translation | ✅ | 5.7, Q2 |
| Structured Retrieval mit Metadatenfilter | ✅ | 5.3, 5.7 |
| Mindestens 3 Tools | ✅ | Story 1, 5, 6 |
| Domäne und fokussierte Wissensbasis | ✅ | 1.3, 5.6 |
| Domänenspezifische Prompts | ✅ | Teilgraphen |
| Sicherheitsmaßnahmen | ✅ | 2.3, 4.7, 4.8 |
| LangChain mit OpenRouter | ✅ | 4.5 |
| Fehlerbehandlung | ✅ | 4.9 |
| Validierung der Nutzereingaben | ✅ | 4.8, Q3 |
| Oberfläche mit Streamlit | ✅ | 3.1 |
| Kontext und Quellen anzeigen | ✅ | 4.10, Q1 |
| Tool-Ergebnisse anzeigen | ✅ | 4.10, Q1 |
| Fortschrittsanzeige | ✅ | 4.11 |

### 13.2 Optionale Aufgaben

| Aufgabe | Stufe | Status | Abschnitt |
|---|---|---|---|
| Gesprächsverlauf und Export | Easy | ✅ | 3.1 |
| Visualisierung des RAG-Ablaufs | Easy | ✅ | 4.11, Q2 |
| Quellenangaben in Antworten | Easy | ✅ | 2.7, 4.10 |
| Hilfe-Funktion | Easy | ✅ | 3.1 |
| Multi-Model-Support | Medium | ✅ | 4.5 |
| Echtzeit-Aktualisierung der Wissensbasis | Medium | ❌ | 11 |
| Schutz vor Prompt Injection | Medium | ✅ | 4.8 |
| Authentifizierung und Personalisierung | Medium | ❌ | 11 |
| Token-Verbrauch und Kosten | Medium | ✅ | 4.12 |
| Visualisierung der Tool-Ergebnisse | Medium | ✅ | 3.1, Story 1 |
| Export als PDF, CSV, JSON | Medium | ✅ JSON und CSV, PDF optional | 3.1 |
| Remote-MCP-Server anbinden | Medium | ❌ | 11 |
| Rate Limiting und Key-Management | Medium | ✅ | 4.12 |
| Logging und Monitoring | Medium | ✅ | 6, 7.3 |
| Hybrid Search | Hard | ⏭ Phase 4 | 5.7 |
| A/B-Tests von RAG-Strategien | Hard | ❌ | 11 |
| Automatische Aktualisierung der Wissensbasis | Hard | ❌ | 11 |
| Mehrsprachigkeit | Hard | ⏭ Phase 4 | 12 |
| Analytics-Dashboard | Hard | ❌ | 11 |
| Tools als MCP-Server | Hard | ⏭ Phase 4 | 9 |
| RAG-Evaluation mit RAGAs | Hard | ✅ | 8.6 |

**Bonus:** Phase 1 erfüllt sieben mittlere und eine schwere optionale Aufgabe. Verlangt sind mindestens zwei mittlere und eine schwere.

### 13.3 Bewertungskriterien

| Kriterium | Nachweis |
|---|---|
| Prinzipien von RAG verstehen | RAG-Teilgraph, Visualisierung, README |
| Tool Calling erklären | Ablauf in 4.2, Tool-Vertrag in 4.3 |
| Code-Organisation | Projektstruktur in 7.4 |
| Fehlerszenarien und Grenzfälle | Fehlerfälle je Story, 4.9 |
| Frontend | Streamlit nach 3.1 |
| Lauffähiges Projekt | Abnahme Phase 1 |
| Relevante Wissensbasis | 5.6 |
| Sicherheit | 2.3, 4.7, 4.8 |
| Probleme und Verbesserungen benennen | Abschnitt 11, README |

---

## 14. Referenzen

- [Turing College: AI Engineering Kurs](https://www.turingcollege.com/de/ai-engineering-kurs)
- [LangGraph: Interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph: Subgraphs](https://docs.langchain.com/oss/python/langgraph/use-subgraphs)
- [LangGraph: Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- [OpenAI API: Function Calling](https://developers.openai.com/api/docs/guides/function-calling)
- [OpenRouter: Dokumentation](https://openrouter.ai/docs)
- [OpenRouter: Zero Data Retention](https://openrouter.ai/blog/insights/zero-data-retention/)
- [OpenRouter: Usage Accounting](https://openrouter.ai/docs/guides/administration/usage-accounting)
- [OpenRouter: Embeddings](https://openrouter.ai/docs/api/reference/embeddings)
- [RAGAs: Dokumentation](https://docs.ragas.io)
- [Docker Compose: Startreihenfolge](https://docs.docker.com/compose/how-tos/startup-order/)
- [G-BA: Qualitätsberichte der Krankenhäuser](https://www.g-ba.de/themen/qualitaetssicherung/datenerhebung-zur-qualitaetssicherung/datenerhebung-qualitaetsbericht/)
- [BMG: Pflegeberatung](https://www.bundesgesundheitsministerium.de/themen/pflege/online-ratgeber-pflege/pflegeberatung)
- [BMG: Beschwerden über Kranken- oder Pflegeversicherung](https://www.bundesgesundheitsministerium.de/service/buergertelefon/beschwerden-ueber-die-kranken-oder-pflegeversicherung)
- [Brainstorming Skill von obra/superpowers](https://github.com/obra/superpowers/blob/main/skills/brainstorming/SKILL.md)
- [ASD-STE100 Skill von danyuchn](https://github.com/danyuchn/asd-ste100-skill)
