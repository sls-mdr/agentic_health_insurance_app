# Design: Phase 1 der Krankenkassen-App – Aufbau über einen durchgehenden Skelett-Pfad

**Datum:** 30. Oktober 2026
**Grundlage:** `docs/krankenkassenapp_prototyp_gesamtspezifikation_v2.md` (im Folgenden „Spezifikation“), Kursaufgabe `125.md`
**Status:** Entwurf zur Freigabe

Dieses Dokument ersetzt die Spezifikation nicht. Es legt fest, **in welcher Reihenfolge** Phase 1 gebaut wird, und schließt die Lücken, die die Spezifikation offenlässt. Wo nichts anderes steht, gilt die Spezifikation.

---

## 1. Absicht

Phase 1 erfüllt das Sprint-2-Projekt vollständig (Spezifikation 1.4, 13). Gleichzeitig steht der **gesamte Technik-Stack** aus Spezifikation 1.5: Streamlit, FastAPI, LangChain, LangGraph mit Postgres-Checkpointer, ChromaDB, PostgreSQL, Kafka und Kafbat UI.

Die Anwendung soll auch nach dem Kurs weiterleben. Deshalb ist der volle Stack eine Anforderung und kein optionaler Zusatz. Phase 2 bis 4 bauen auf diesem Fundament auf.

Bis zur Abgabe sind es etwa zwei Wochen. Der Aufwand übersteigt die 20 bis 25 Stunden aus der Kursaufgabe deutlich. Das ist bewusst so entschieden.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**

- Die Abnahme von Phase 1 (Spezifikation 9) ist erfüllt: Eine Person fragt im Chat zu ihrer Pflegesituation, zu einem Bescheid und zu ihren Leistungen. Die Oberfläche zeigt Quellen, Tool-Ergebnisse, Fortschritt und Kosten. Kafbat UI zeigt die Ereigniskette. Das README enthält die RAGAs-Ergebnisse.
- Alle Punkte aus Spezifikation 13 mit Status ✅ sind umgesetzt.
- Nach jedem Meilenstein ab M0 gibt es einen lauffähigen und vorführbaren Stand.

**Nicht-Ziele (Phase 1)**

- Die Use Cases 2, 3, 4 und 7, das Profilgedächtnis, die Transactional Outbox und die Microservices sind nicht Teil von Phase 1.
- Die Collections `conversation_memory`, `profile_context`, `health_knowledge` und `glossary` bleiben leer.
- Mehrsprachigkeit, Hybrid Search und MCP-Server sind nicht Teil von Phase 1.
- Alles aus Spezifikation 11 bleibt ausgeschlossen.

**Anti-Ziele** (das Projekt ist gescheitert, auch wenn alles technisch läuft)

- Ein Modell erfindet Leistungsdaten, Fristen oder Quellen.
- Eine Aktion mit Außenwirkung, also Rückruf oder Speichern eines Entwurfs, geschieht ohne Bestätigung.
- Leistungs-, Diagnose- oder Bescheiddaten erreichen eine andere Route als `PRIVATE_DATA`.
- Erst kurz vor der Abgabe läuft zum ersten Mal ein Ablauf von Anfang bis Ende.

## 3. Randbedingungen

- Das Zielgerät ist ein MacBook Pro M2 mit 16 GB RAM. Alle Container müssen ARM64-Images haben, und der gesamte Compose-Stack muss neben IDE und Browser laufen.
- Die Entwicklung läuft zurzeit unter WSL2 (Linux). Compose muss auf beiden Plattformen laufen.
- Alle Modelle und Embeddings laufen über OpenRouter. Es gibt keinen lokalen Modellserver.
- Python 3.13, exakt fixierte Abhängigkeiten.

## 4. Ansätze

| | Ansatz | Abwägung |
|---|---|---|
| **A** ✅ gewählt | **Skelett-Pfad zuerst:** Zuerst entsteht eine dünne Kette durch alle Dienste, danach werden die Use Cases einzeln und vollständig gebaut. | Riskante Verbindungsstellen (Kafka auf ARM, Checkpointer mit Interrupts, NDJSON-Streaming nach Streamlit) zeigen sich am ersten oder zweiten Tag. Nach jedem Schritt gibt es einen vorführbaren Stand. Dafür müssen Router und Antwortvertrag später nachgeschärft werden. |
| B | Schichtweise nach Spezifikation 9: Fundament, dann RAG, dann Use Cases, die Oberfläche zuletzt. | Die Schichten sind sauber getrennt, aber der erste Durchlauf von Anfang bis Ende kommt spät. Fehler im Zusammenspiel fallen dann in die letzten Tage. |
| C | Erst die Python-Pakete mit Unit- und Graph-Tests, die Infrastruktur zuletzt. | Das ist bei diesem Stack das größte Risiko, weil die Integration erst ganz am Ende stattfindet. |

Gewählt wurde **A**. Der Grund: Die Abgabe ist fest, und das Ergebnis muss sicher lauffähig sein.

## 5. Meilensteine

Jeder Meilenstein endet mit grünen Tests, `docker compose up` ohne Fehler und einem kurzen Vorführablauf. Die Reihenfolge ist verbindlich.

### M0 – Skelett-Pfad (Use Case 1 in dünner Form)

Ziel: Eine echte Frage läuft durch alle Dienste.

- Ein uv-Workspace mit der Struktur aus Spezifikation 7.4. In Phase 1 entstehen nur `apps/streamlit_ui` und `apps/orchestrator_api` sowie die nötigen Pakete unter `packages/`.
- Docker Compose mit `postgres`, `chromadb`, `kafka` (KRaft, ein Knoten), `kafbat-ui`, `migration`, `orchestrator-api` und `streamlit-ui`, jeweils mit Healthchecks (Spezifikation 7.3).
- Alembic-Basisschema für die Tabellen aus Spezifikation 5.1, die Phase 1 braucht. Dazu ein kleiner Seed mit drei Profilen und Leistungsdaten.
- Der Ereignisumschlag (Spezifikation 6.2) als Pydantic-Modell, ein asynchroner Kafka-Producer und die sechs Topics.
- `ModelRegistry` mit **einer** Rolle (`PRIVATE_DATA` inklusive ZDR-Provider-Präferenz).
- Hauptgraph mit `AsyncPostgresSaver`: `validate_input` → `safety` (Stub) → `route_intent` → Teilgraph `benefit_history` (nur `get_benefit_history` und eine Textantwort) → `finalize_response`.
- FastAPI: `POST /sessions` bindet ein Profil an eine Sitzung. `POST /chat` liefert NDJSON mit `step`-Zeilen und einer abschließenden `ChatResponse`-Zeile.
- Streamlit: Profilauswahl, Chat, Fortschritt in `st.status`, Tool-Ergebnis als Tabelle.
- Smoke-Test: Die Frage „Welche Behandlungen hatte ich 2025?“ liefert eine Antwort. Kafbat UI zeigt die Ereignisse mit gemeinsamer `correlation_id`.

### M1 – Plattform-Kern

- Alle drei Modellrollen, die `ModelPolicy` je Teilgraph (Spezifikation 2.4) und der Cloud-Datenfilter (4.7).
- Kostenerfassung: `usage` von OpenRouter je Aufruf, das Ereignis `model.usage.recorded` und der Wert `usage` in der `ChatResponse`.
- Bestätigungen: LangGraph `interrupt()` und Fortsetzen mit `Command(resume=…)`. FastAPI bietet `POST /chat/confirm`. Streamlit zeigt Bestätigen und Ablehnen als Schaltflächen. Getestet wird das zunächst an einer Testaktion.
- Fehlerverhalten nach Spezifikation 4.9 mit einem Korrekturversuch für Tool Calls.
- Eingabevalidierung `ChatInput` (4.8) und Prüfung, ob die Profil-ID zur Sitzung gehört.
- Token-Bucket je Sitzung.
- Der vollständige Seed nach Spezifikation 5.2 mit 50 Profilen und festem Zufallswert.
- Strukturierte JSON-Logs (structlog) ohne Modellgedanken und ohne Schlüssel.

### M2 – RAG-Grundlage

- Quelldateien und Begleitdateien unter `knowledge/legal_knowledge/` und `knowledge/care_knowledge/` (siehe Abschnitt 6.3).
- `infra/seed/ingest_knowledge.py` mit Chunking nach 5.6. Das Skript ist idempotent und überspringt Chunks mit gleichem Inhalts-Hash und gleichem Embedding-Modell.
- RAG-Teilgraph nach 5.7 mit allen sechs Knoten. Dazu die RRF-Fusion und die Prüfung der Quellenmarken in `finalize_response`.
- Streamlit: Quellenliste mit Nummer, Titel, Ausschnitt und Link. Die RAG-Visualisierung zeigt Originalfrage, Suchvarianten und Treffer mit Score.

### M2a – Erster RAGAs-Lauf

Ein schlanker RAGAs-Lauf direkt nach M2, mit einer Teilmenge des Testsatzes und mit und ohne Query Translation. So steht die einzige schwere Zusatzaufgabe früh. M7 erweitert den Lauf auf den vollständigen Testsatz.

### M3 – Use Case 6: Pflege-Lotse

Umsetzung nach Spezifikation Story 6, ohne Schritt 11 (Profilgedächtnis, Phase 2). Dazu kommen der Krisentext (Abschnitt 6.6), `find_contact_point` und `request_callback` mit Bestätigung.

### M4 – Use Case 5: Bescheid und Widerspruch

Umsetzung nach Spezifikation Story 5. Dazu gehören die Bescheid-Quelle aus Abschnitt 6.1 und der Fristenrechner aus Abschnitt 6.2.

### M5 – Use Case 1: Leistungsnachweis vollständig

Story 1 wird vollständig umgesetzt: Klärung von Zeitraum und Detailgrad, Gruppierung, Tabelle und alle Fehlerfälle. Die Begriffserklärungen (Schritt 7) kommen in Phase 1 aus dem Modell und sind als allgemeine Einordnung gekennzeichnet (Spezifikation 2.7), weil `glossary` und `health_knowledge` noch leer sind.

### M6 – Oberfläche und Querschnitt

Kosten je Nachricht und je Sitzung, Hilfe mit Beispielsätzen je Use Case, Export als JSON, Markdown und CSV, Härtung gegen Prompt Injection, Demo-Reset sowie eine Antwort für Anliegen aus späteren Phasen.

### M7 – Qualität

- Graph-Tests mit simulierten Modellen (Spezifikation 8.2) für alle Teilgraphen.
- Integrationstests (8.4) gegen den laufenden Compose-Stack.
- End-to-End-Tests (8.7) auf API-Ebene, also httpx gegen FastAPI mit echtem OpenRouter. Dazu ein Smoke-Test mit Streamlit `AppTest`.
- Ein Modell-Evaluationssatz (8.5) für die Auswahl der Modelle.
- RAGAs (8.6) mit und ohne Query Translation, die Ergebnisse als Tabelle.

### M8 – Abgabe

README mit Architektur, Begründung des Chunkings, RAGAs-Ergebnissen, Grenzen und Verbesserungsideen. Dazu ein Vorführskript mit festen Profilen und Sätzen.

## 6. Entscheidungen, die die Spezifikation offenlässt

Alle Punkte in diesem Abschnitt sind **meine Entscheidungen**. Sie wurden nicht mit dir abgestimmt und sind zur Prüfung markiert.

### 6.1 Bescheid-Quelle

Der Seed erzeugt fiktive Bescheide als Text in der Tabelle `document` und ordnet sie Profilen zu. Mindestens ein Bescheid hat eine unklare Rechtsbehelfsbelehrung.

Zusätzlich gibt es einen Upload für PDF- und Textdateien bis 5 MB (Spezifikation 4.8). Der Text wird mit `pypdf` extrahiert. OCR gibt es nicht. Eine unlesbare Datei führt zum Fehlerfall „Dokument unlesbar“.

`extract_notice_content` arbeitet mit strukturierter Ausgabe über `PRIVATE_DATA`.

### 6.2 Fristenrechner

Der Fristenrechner `calculate_deadline` ist deterministischer Python-Code ohne Modell. Er arbeitet so:

- Die Bekanntgabe gilt nach § 37 Abs. 2 SGB X in der aktuellen Fassung am vierten Tag nach der Aufgabe zur Post als erfolgt, wenn kein bestätigtes Zugangsdatum vorliegt.
- Die Widerspruchsfrist beträgt nach § 84 SGG einen Monat.
- Fehlt die Rechtsbehelfsbelehrung oder ist sie fehlerhaft, gilt nach § 66 SGG ein Jahr. Bei einer unklaren Belehrung nennt das System kein Enddatum.
- Fällt das Fristende auf einen Samstag, Sonntag oder Feiertag, verschiebt es sich auf den nächsten Werktag (§ 64 SGG). Es zählen **nur bundesweite Feiertage**. Das ist eine bewusste Vereinfachung, und das README nennt sie.

Das Ergebnis enthält den Rechenweg als Liste von Schritten, die die Oberfläche anzeigt.

### 6.3 Wissensbasis-Inhalte

- `legal_knowledge`: § 37 SGB X, §§ 62–66, 77–86 SGG, § 13 SGB V und die BMG-Seite zu Beschwerden. Dazu zwei bis drei eigene fiktive Merkblätter, etwa „Widerspruch einlegen“.
- `care_knowledge`: §§ 7a, 14, 15, 18, 36–45 SGB XI, BMG-Seiten zu Pflegeberatung und Pflegeleistungen und zwei bis drei eigene fiktive Merkblätter.
- Die Texte werden einmalig manuell heruntergeladen und als Markdown mit `meta.yaml` (URL, Titel, Stand) abgelegt.

### 6.4 `search_verified_health_information` in Phase 1

Das Tool sucht in Phase 1 über den RAG-Teilgraphen in `care_knowledge`. Ab Phase 3 kommt `health_knowledge` dazu.

### 6.5 `find_contact_point` und `request_callback`

- Es gibt eine neue Seed-Tabelle `contact_point` mit fiktiven Pflegestützpunkten und Beratungsstellen je Region.
- `request_callback` schreibt in `callback_request` und verwendet einen `idempotency_key`.
- Wie in Spezifikation 6.5 veröffentlicht der Dienst das Ereignis vor dem Commit.

### 6.6 Sicherheitsknoten und Krisentext

- Die Regeln sind deterministisch. Sie prüfen Krisenbegriffe, typische Muster von Prompt Injection, die Profil-ID und erlaubte Tools. Zusätzlich gibt es eine Klassifikation mit strukturierter Ausgabe über `PRIVATE_DATA` für Fälle, die die Regeln nicht eindeutig erkennen.
- Der Krisentext ist eine feste Vorlage in `locales/de.json`. Er nennt den Notruf 112, die Telefonseelsorge (0800 111 0 111 und 0800 111 0 222) und den ärztlichen Bereitschaftsdienst 116 117.

### 6.7 Router

- `route_intent` verwendet strukturierte Ausgabe mit den Werten `benefit_history`, `notice_objection`, `care_guidance`, `later_phase` und `smalltalk_or_unclear`.
- Bei `later_phase` antwortet die App mit einem festen Text, der die verfügbaren Themen nennt.

### 6.8 Export

Exportiert wird als JSON, Markdown und CSV. CSV enthält die Tool-Ergebnisse. Die Spezifikation widerspricht sich an dieser Stelle (3.1 nennt JSON und Markdown, 13 nennt JSON und CSV). Ich nehme alle drei Formate.

### 6.9 Oberflächentexte

Feste Texte stehen von Anfang an in `locales/de.json`. Das kostet wenig und erleichtert Phase 4.

### 6.10 Umfang und Termin

- Die Abgabe ist etwa am 13. November 2026.
- Kein Meilenstein wird gestrichen, denn du willst Phase 1 vollständig.
- Wird die Zeit knapp, verschiebt sich die Abgabe. Der Umfang bleibt gleich.

### 6.11 Modellrollen im RAG-Teilgraphen

Der RAG-Teilgraph übernimmt die Modellrolle von der `ModelPolicy` des aufrufenden Use Case. Er wählt sie nicht selbst.

- **Use Case 5:** Alle RAG-Knoten laufen auf `PRIVATE_DATA`. Die optionale Cloud-Übertragung von Bescheidtext mit Bestätigung entfällt in Phase 1.
- **Use Case 6:** Gemäß Spezifikation 4.7 erhalten `CLOUD_STANDARD` und `CLOUD_REASONING` die nötige Situationsbeschreibung. Der Cloud-Datenfilter entfernt vorher Name, Versichertennummer, Geburtsdatum und Adresse. Profildaten verarbeitet nur `PRIVATE_DATA`.

### 6.12 Rückfall bei der ZDR-Prüfung

Bevorzugt wird ein ZDR-Endpunkt mit Function Calling. Gibt es keinen, sendet `PRIVATE_DATA` nur `data_collection: deny`. Die Abweichung steht in der Konfiguration, im Readiness-Log und im README. Diese Lockerung ist vertretbar, weil alle Daten fiktiv sind.

### 6.13 Vorführung

Die Vorführung findet live auf dem eigenen Rechner statt. Das README enthält eine Startanleitung mit eigenem OpenRouter-Schlüssel. Es gibt keinen zusätzlichen Aufwand für fremde Plattformen.

### 6.14 RAGAs-Testsatz (deine Entscheidung)

Der RAGAs-Testset-Generator erzeugt den Testsatz aus den Chunks: mindestens 30 Fragen je Collection, mit Referenzantwort und erwarteten Quellen. Du prüfst eine Stichprobe von etwa 15 Fragen gründlich. Offensichtlich falsche Fragen werden entfernt. Der Testsatz wird versioniert in `tests/rag_evaluation/` abgelegt.

### 6.15 Kosten (deine Entscheidung)

Die Ausgabengrenze ist bei OpenRouter hinterlegt. Alle Tests dürfen gegen echte Modelle laufen. Graph-Tests verwenden trotzdem simulierte Modelle, weil sie Abläufe prüfen und keine Modellqualität (Spezifikation 8.2).

### 6.16 Sprache (deine Entscheidung, meine Auslegung)

Englisch sind README, Vorführskript und Notizen, Code, Kommentare, Docstrings, Commit-Nachrichten und der Implementierungsplan.

Deutsch bleiben, gemäß Spezifikation, die Oberfläche (`locales/de.json`), die Wissensbasis, Prompts und Kundentexte. Die Anwendung richtet sich an deutsche Versicherte und arbeitet mit deutschem Recht. Englisch in der Oberfläche kommt mit Phase 4.

### 6.17 Technik-Details

- `uv` für Workspace und Lockfile.
- `aiokafka` als Producer.
- `langgraph-checkpoint-postgres`.
- `httpx` für den NDJSON-Stream in Streamlit.
- Rate Limiting im Speicher des Prozesses, ausreichend für einen einzelnen Knoten.
- Die Kosten für Embeddings werden ebenfalls erfasst.

## 7. Dem Umsetzenden überlassen

- Die konkreten Modellnamen je Rolle. Für `PRIVATE_DATA` muss vorher über die OpenRouter-API geprüft werden, dass ZDR-Endpunkte mit Function Calling verfügbar sind.
- Das genaue Tabellenschema über die Spezifikation 5.1 hinaus.
- Die Formulierung der Systemprompts.
- Die Gestaltung der Streamlit-Oberfläche innerhalb der Vorgaben aus Spezifikation 3.1.
