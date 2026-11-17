# Design: Frontend „Weiche Karten“ in Blau und Weiß

**Datum:** 17. November 2026
**Status:** Entwurf zur Freigabe
**Betrifft:** `apps/streamlit_ui/` und neu `.streamlit/config.toml`
**Entwurf:** Richtung C aus https://claude.ai/artifact/CaiqAF6Xv82Zb3utgcVLY1

## 1. Absicht

Das Streamlit-Frontend soll moderner wirken und mehr nach Krankenkasse aussehen. Vorbild ist die
ruhige, aufgeräumte Art von Notion, die Farben sind Blau und Weiß. Die App wird im Kurs gezeigt.
Deshalb bleiben die Technik-Details sichtbar, heben sich aber deutlich als dunkelgraue Boxen vom
Kassen-Teil ab.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**
- Look von Entwurf C: hellblauer Hintergrund, weiße Seitenleiste, jede Antwort auf einer weißen
  Karte mit weichem Schatten und runden Ecken, eigene Fragen in kräftig blauen Blasen.
- Alle Technik-Details stehen in derselben dunkelgrauen Box mit der Marke „TECHNIK“.
- Die Technik-Box steht unter dem Inhalt einer Antwort.

**Nicht-Ziele**
- Keine neuen Funktionen und keine Änderungen an der API oder an Texten der Antworten.
- Kein Dunkelmodus. Die App bleibt hell.
- Keine Anlehnung an eine echte Krankenkasse (Logo, Name, Farben).

**Anti-Ziele**
- Technik-Details werden schwerer zu finden als heute.
- CSS hängt an Streamlit-internen Klassennamen (`stChatMessage`, `css-…`) und bricht beim
  nächsten Update.
- Bestätigungs-Knöpfe, das Prüf-Formular, Uploads oder Tabellen funktionieren nicht mehr.

## 3. Lösungswege

| Weg | Inhalt | Abwägung |
|---|---|---|
| **1** | **Theme in `config.toml` + CSS an eigenen Ankern (`st.container(key=…)` → Klasse `st-key-…`)** | **Gewählt.** Anker gehören uns, wenig Bruchgefahr, Technik lässt sich sauber als eigene Sorte markieren. Views müssen leicht umgebaut werden. |
| 2 | Theme + CSS auf Streamlit-Interna | Kaum Codeänderung, aber bricht bei Updates, und Technik ist nicht von Inhalt unterscheidbar. |
| 3 | Antworten als eigenes HTML | Volle Gestaltung, aber keine Streamlit-Elemente mehr in den Karten (Knöpfe, Tabellen, Expander). Scheidet aus. |

## 4. Gestaltung

**Theme (`.streamlit/config.toml`, im Repo-Wurzelverzeichnis, wird im Docker-Image mitkopiert):**

| Einstellung | Wert |
|---|---|
| `base` | `light` |
| `backgroundColor` | `#eef3f9` |
| `secondaryBackgroundColor` | `#ffffff` |
| `textColor` | `#1c2838` |
| `primaryColor`, `linkColor` | `#2f6fde` |
| `borderColor` | `#e3e9f1` |
| `[theme.sidebar] backgroundColor` | `#ffffff` |
| `font` | Nunito Sans (Google Fonts) |
| `baseRadius` | `12px` |

**Eigene Farben im Stylesheet:** gedämpfter Text `#66748a`; Technik-Box Hintergrund `#2b3036`,
Text `#e6e9ed`, Nebentext und Marke `#9aa3ad`, Trennlinien `#3d434b`.

**Stylesheet:** neues Modul `apps/streamlit_ui/theme.py` mit `inject_styles()`, das einmal pro
Lauf über `st.html("<style>…</style>")` eingefügt wird. Es spricht nur Klassen `st-key-…` an:

| Anker (Präfix des Keys) | Aussehen |
|---|---|
| `answer-…` | weiße Karte, Radius 14px, Schatten `0 2px 10px rgba(28,40,56,.06)`, Innenabstand 16–18px |
| `user-…` | blaue Blase `#2f6fde`, weiße Schrift, Radius 12px |
| `tech-…` | dunkelgraue Box (Farben oben), Radius 8px; Marke „TECHNIK“ per CSS `::before` oben rechts, Monospace, klein, Großbuchstaben. Text, Tabellen, Expander und Status darin in hellen Farben. |

## 5. Was als Technik gilt

| Element | Heute | Künftig |
|---|---|---|
| Live-Status „Anfrage läuft …“ mit allen Schritten | `app.py::_consume` | Technik-Box `tech-status` |
| „Details“: Modellaufrufe, Tokens, Kosten, Schritte | `costs.py::render_details` | Technik-Box `tech-details-<n>` |
| „RAG-Ablauf“ | `rag_view.py` | Technik-Box `tech-rag-<n>` |
| Kosten und Tokens der Sitzung (Seitenleiste) | `costs.py::render_session_costs` | Technik-Box `tech-costs` |
| Antworttext, Quellen, Tool-Ergebnisse, Bestätigung, Prüf-Formular | verschiedene | Inhalt in der Antwort-Karte |

*(Meine Entscheidung:)* Die Relevanz-Zahl in der Quellenliste bleibt dort. Sie ist Teil der
Quelle und eine eigene Box dafür wäre unruhig.

## 6. Aufbau einer Antwort

In `render_assistant` neue Reihenfolge, alles in `st.container(key=f"answer-{n}")`:
1. Antworttext
2. Quellen
3. Tool-Ergebnisse
4. Bestätigung bzw. Prüf-Formular
5. RAG-Ablauf (Technik)
6. Details (Technik)

`n` ist der Index der Nachricht im Verlauf, damit Keys bei jedem Neuladen eindeutig und stabil
sind. Eigene Fragen stehen in `st.container(key=f"user-{n}")` innerhalb von
`st.chat_message("user")`.

## 7. Kleinere Entscheidungen (meine)

- Avatare: `:material/person:` für die Person, `:material/health_and_safety:` für den Assistenten.
- Seiten-Icon `:material/health_and_safety:` statt 💬, Titel bleibt „KK-Assistent“.
- Überschrift „Hallo <Vorname>“ mit Unterzeile „Fragen zu Leistungen, Pflege und Bescheiden“,
  ohne Emoji. Vorname = erstes Wort von `display_name`.
- Die Technik-Marke kommt nur aus CSS, nicht aus Python-Text. Dadurch ändern sich keine Texte in
  `domain/texts`.

## 8. Prüfung

- Unit-Tests mit `streamlit.testing.v1.AppTest`: Nach einer Antwort gibt es Container mit Keys
  `answer-0`, `tech-rag-0`, `tech-details-0`; die Technik-Container stehen nach dem Inhalt; der
  Kosten-Container `tech-costs` existiert in der Seitenleiste.
- Bestehende UI-Tests (`tests/unit/test_streamlit_*.py`) bleiben grün.
- Sichtprüfung im laufenden Container nach Neubau des Images: eine Leistungsfrage, eine Pflegefrage
  mit RAG-Ablauf und ein Bescheid mit Bestätigung. Screenshot zum Vergleich mit Entwurf C.

## 9. Dem Builder überlassen

- Die genauen CSS-Selektoren innerhalb der `st-key-…`-Container für Text, Expander und Tabellen
  in der Technik-Box.
- Ob `inject_styles()` den CSS-Text als Konstante oder aus einer `.css`-Datei liest.
