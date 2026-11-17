# Frontend „Weiche Karten“ – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Das Streamlit-Frontend bekommt den Look von Entwurf C (Blau/Weiß, Antwort-Karten, blaue Fragen-Blasen), und alle Technik-Details stehen in dunkelgrauen „TECHNIK“-Boxen.

**Architecture:** `.streamlit/config.toml` setzt Farben, Schrift und Rundungen. `apps/streamlit_ui/theme.py` fügt ein Stylesheet ein, das nur Klassen `st-key-…` anspricht. Die Views legen ihre Inhalte in `st.container(key=…)` mit den Präfixen `answer-`, `user-` und `tech-`.

**Tech Stack:** Streamlit 1.66.1, `streamlit.testing.v1.AppTest`, pytest.

**Spec:** `docs/superpowers/specs/2026-11-17-frontend-weiche-karten-design.md`

## Global Constraints

- CSS spricht ausschließlich `st-key-…`-Klassen an (z. B. `[class*="st-key-tech-"]`), nie `stChatMessage`, `data-testid` oder `css-…`.
- Farben: Hintergrund `#eef3f9`, Karten/Seitenleiste `#ffffff`, Text `#1c2838`, gedämpft `#66748a`, Akzent/Links `#2f6fde`, Rahmen `#e3e9f1`; Technik `#2b3036` / Text `#e6e9ed` / Nebentext `#9aa3ad` / Linien `#3d434b`.
- Schrift Nunito Sans, `baseRadius` 12px, Karten-Radius 14px, Karten-Schatten `0 2px 10px rgba(28,40,56,.06)`, Technik-Radius 8px.
- Key-Präfixe: `answer-<n>`, `user-<n>`, `tech-rag-<n>`, `tech-details-<n>`, `tech-status`, `tech-costs`; `<n>` = Index der Nachricht im Verlauf.
- Keine Änderung an Texten in `domain/texts`, an der API oder an `orchestrator_api.contracts`.
- Unit-Tests: `.venv/bin/python -m pytest -q tests/unit`.

## Review Focus

1. Verlauf mit mehreren Antworten → jede Antwort hat eigene, eindeutige Keys (`answer-0`, `answer-1`), kein `DuplicateWidgetID`/Key-Fehler. Test in Task 2.
2. Bestätigung und Prüf-Formular in einer Antwort-Karte → Knöpfe funktionieren weiter. Bestehender Test `test_confirmation_buttons_call_api_once` bleibt grün (Task 2).
3. Antwort ohne RAG-Ablauf und ohne Usage → keine leere Technik-Box. Test in Task 2.
4. Bestätigungs-Lauf (`_handle_confirmation`) zeigt ebenfalls den Status in `tech-status`, ohne doppelten Key. Test in Task 3.
5. Neues Profil gewählt → Überschrift zeigt den neuen Vornamen. Test in Task 1.

## Test-Helfer (in `tests/unit/test_streamlit_app.py`, von Task 1 angelegt)

```python
def block_keys(node) -> list[str]:
    """Keys of all keyed containers below node, in render order."""
```
Läuft rekursiv über `node.children.values()` und sammelt `child.key` für Blöcke mit gesetztem Key (`type(child).__name__ == "Block"`).

---

### Task 1: Theme, Stylesheet und Kopfbereich

**Files:**
- Create: `.streamlit/config.toml`
- Create: `apps/streamlit_ui/theme.py`
- Modify: `apps/streamlit_ui/app.py` (`main`)
- Test: `tests/unit/test_streamlit_app.py`, `tests/unit/test_streamlit_theme.py` (neu)

**Interfaces:**
- Produces: `STYLES: str` (CSS ohne `<style>`-Tags) und `inject_styles() -> None` in `streamlit_ui.theme`; `first_name(display_name: str) -> str` in `streamlit_ui.app`.

- [ ] **Step 1: Failing tests schreiben**

```python
# tests/unit/test_streamlit_theme.py
import tomllib
from pathlib import Path
import pytest
from streamlit_ui.theme import STYLES

pytestmark = pytest.mark.unit
ROOT = Path(__file__).resolve().parents[2]

def test_config_sets_brand_theme():
    theme = tomllib.loads((ROOT / ".streamlit/config.toml").read_text())["theme"]
    assert theme["base"] == "light" and theme["primaryColor"] == "#2f6fde"
    assert theme["backgroundColor"] == "#eef3f9" and theme["sidebar"]["backgroundColor"] == "#ffffff"
    assert "Nunito Sans" in theme["font"]

def test_styles_use_only_own_key_anchors():
    assert '[class*="st-key-tech-"]' in STYLES and '[class*="st-key-answer-"]' in STYLES
    assert '[class*="st-key-user-"]' in STYLES and "TECHNIK" in STYLES and "#2b3036" in STYLES
    for internal in ("stChatMessage", "data-testid", ".css-"):
        assert internal not in STYLES
```

```python
# tests/unit/test_streamlit_app.py
def test_header_greets_selected_person(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    assert at.title[0].value == "Hallo Max"

def test_first_name():
    from streamlit_ui.app import first_name
    assert first_name("Max Beispiel") == "Max" and first_name("") == ""
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_streamlit_theme.py tests/unit/test_streamlit_app.py`
Expected: FAIL (`.streamlit/config.toml` fehlt, `streamlit_ui.theme` fehlt, Titel ist „KK-Assistent“).

- [ ] **Step 3: Umsetzen**

- `config.toml`: Werte aus Spec §4; `font = "'Nunito Sans':https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;600;700&display=swap"`, `[theme.sidebar] backgroundColor = "#ffffff"`, `showSidebarBorder = true`.
- `theme.py`: `STYLES` enthält Regeln für `answer-` (Karte), `user-` (blaue Blase, weiße Schrift auch für Absätze darin), `tech-` (Box, Text/Links/Captions/Expander-Überschriften hell, `position: relative`, Marke per `::before { content: "TECHNIK"; position: absolute; top: 8px; right: 10px; … }`, Innenabstand oben rechts frei). `inject_styles()` ruft `st.html(f"<style>{STYLES}</style>")`.
- `main`: `set_page_config(page_title="KK-Assistent", page_icon=":material/health_and_safety:")`, danach `inject_styles()`; Titel `st.title(f"Hallo {first_name(...)}")` mit dem Namen des gewählten Profils, darunter `st.caption("Fragen zu Leistungen, Pflege und Bescheiden")`. `_select_profile` gibt dafür zusätzlich den Anzeigenamen zurück oder legt ihn in `st.session_state["person_name"]` ab.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add .streamlit/config.toml apps/streamlit_ui/theme.py apps/streamlit_ui/app.py tests/unit/test_streamlit_theme.py tests/unit/test_streamlit_app.py
git commit -m "feat(ui): blue/white theme, key-anchored styles and greeting header"
```

### Task 2: Antwort-Karte, Fragen-Blase, Technik in der Antwort

**Files:**
- Modify: `apps/streamlit_ui/views/chat.py` (`render_assistant`, `render_history`)
- Modify: `apps/streamlit_ui/views/rag_view.py` (`render_rag_trace`), `apps/streamlit_ui/views/costs.py` (`render_details`)
- Modify: `apps/streamlit_ui/app.py` (`_show_and_store`, Ausgabe der eigenen Frage)
- Test: `tests/unit/test_streamlit_app.py`

**Interfaces:**
- Consumes: `block_keys` (Test-Helfer).
- Produces: `render_assistant(response: ChatResponse, n: int) -> None`, `render_user(text: str, n: int) -> None` in `views/chat.py`; `render_rag_trace(trace, n: int)` und `render_details(response, n: int)` legen ihren Inhalt in `tech-rag-<n>` bzw. `tech-details-<n>` und tun nichts, wenn es nichts zu zeigen gibt (`trace is None`; keine `usage.calls` und keine `steps`).

- [ ] **Step 1: Failing tests schreiben**

```python
def test_answer_is_card_with_tech_after_content(monkeypatch):
    client = FakeApiClient(answer="Antwort")  # stream_chat liefert zusätzlich steps=[GraphStep(...)]
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Frage").run()
    keys = block_keys(at.main)
    assert "user-0" in keys and "answer-0" in keys and "tech-details-0" in keys
    assert keys.index("answer-0") < keys.index("tech-details-0")
    assert "tech-rag-0" not in keys  # no RAG trace in this answer

def test_two_answers_get_distinct_keys(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Eins").run()
    at.chat_input[0].set_value("Zwei").run()
    assert not at.exception
    keys = block_keys(at.main)
    assert {"answer-0", "answer-1", "user-0", "user-1"} <= set(keys)

def test_rag_trace_goes_into_tech_box(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: RagApiClient())
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Pflegefrage").run()
    assert not at.exception
    keys = block_keys(at.main)
    assert keys.index("answer-0") < keys.index("tech-rag-0") < keys.index("tech-details-0")
```

`FakeApiClient.stream_chat` bekommt dafür `steps=[GraphStep(node="route_intent", label="Anliegen wird erkannt", status="completed", duration_ms=5)]` in der `ChatResponse`. Für den RAG-Test eine Unterklasse `RagApiClient(FakeApiClient)` mit `rag_trace=RagTrace(original_question="q", standalone_question="q", variants=["a"], step_back=None, hits_per_query={}, fused=[], grade_sufficient=True, grade_reason="ok")`.

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_streamlit_app.py`
Expected: FAIL (keine Keys `answer-0`, `user-0`, `tech-details-0`).

- [ ] **Step 3: Umsetzen**

Reihenfolge in `render_assistant` laut Spec §6: Text, Quellen, Tool-Ergebnisse, Bestätigung, RAG-Ablauf, Details, alles in `st.container(key=f"answer-{n}")`. `render_history` zählt mit `enumerate`; die neue Antwort in `app.py` bekommt `n = len(st.session_state["history"])` vor dem Anhängen, ebenso die eigene Frage (`render_user`) und die Bestätigungs-Antwort. Avatare `:material/person:` / `:material/health_and_safety:` in allen `st.chat_message`-Aufrufen.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS, inklusive `test_confirmation_buttons_call_api_once`.

- [ ] **Step 5: Commit**

```bash
git add apps/streamlit_ui/views/chat.py apps/streamlit_ui/views/rag_view.py apps/streamlit_ui/views/costs.py apps/streamlit_ui/app.py tests/unit/test_streamlit_app.py
git commit -m "feat(ui): answer cards, question bubbles, tech boxes inside answers"
```

### Task 3: Live-Status und Sitzungskosten als Technik

**Files:**
- Modify: `apps/streamlit_ui/app.py` (`_consume`), `apps/streamlit_ui/views/costs.py` (`render_session_costs`)
- Test: `tests/unit/test_streamlit_app.py`

**Interfaces:**
- Consumes: `block_keys`.
- Produces: `_consume` legt `st.status` in `st.container(key="tech-status")`; `render_session_costs` legt die beiden Metriken in `st.sidebar.container(key="tech-costs")`.

- [ ] **Step 1: Failing tests schreiben**

```python
def test_live_status_and_costs_are_tech(monkeypatch):
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: FakeApiClient(answer="Antwort"))
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Frage").run()
    assert "tech-status" in block_keys(at.main)
    assert "tech-costs" in block_keys(at.sidebar)

def test_confirmation_run_shows_status_once(monkeypatch):
    client = PendingApiClient()
    monkeypatch.setattr("streamlit_ui.app.get_client", lambda: client)
    at = AppTest.from_file(APP).run()
    at.chat_input[0].set_value("Bitte ausführen").run()
    next(b for b in at.button if b.label == "Bestätigen").click().run()
    assert not at.exception and block_keys(at.main).count("tech-status") == 1
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_streamlit_app.py`
Expected: FAIL (`tech-status`, `tech-costs` fehlen).

- [ ] **Step 3: Umsetzen** wie unter Interfaces beschrieben.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add apps/streamlit_ui/app.py apps/streamlit_ui/views/costs.py tests/unit/test_streamlit_app.py
git commit -m "feat(ui): live status and session costs in tech boxes"
```

### Task 4: Image neu bauen und Sichtprüfung

- [ ] **Step 1: UI-Container neu bauen und starten**

Das Image `kk-app:local` wird vom Dienst `migration` gebaut und von API und UI geteilt.
Run: `docker compose -f infra/compose/docker-compose.yml build && docker compose -f infra/compose/docker-compose.yml up -d streamlit-ui`
Expected: `kk-app-streamlit-ui-1` wird neu erstellt und ist nach kurzer Zeit `healthy`. Die API läuft unverändert weiter.

- [ ] **Step 2: Sichtprüfung** auf `http://localhost:8501` mit Profil Max Beispiel: eine Leistungsfrage („Welche Leistungen hatte ich 2025?“), eine Pflegefrage mit RAG-Ablauf, ein Bescheid mit Bestätigung. Erwartet: hellblauer Hintergrund, weiße Karten, blaue Fragen-Blasen, alle Technik-Teile dunkelgrau mit „TECHNIK“, Knöpfe und Tabellen bedienbar. Abweichungen werden dem Menschen mit Screenshot gemeldet.
