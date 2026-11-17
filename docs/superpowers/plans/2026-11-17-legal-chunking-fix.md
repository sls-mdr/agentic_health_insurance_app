# Gesetzes-Chunking ohne Textverlust – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kein Gesetzestext geht beim Chunking verloren, Aufzählungen bleiben als Struktur erhalten und lange Aufzählungs-Absätze werden pro Nummer geschnitten.

**Architecture:** `chunk_legal` liest Gesetzesdateien künftig zeilenweise nach einem festen Format-Vertrag (Absatz-Start, Fortsetzung, Hinweis) und prüft am Ende die Vollständigkeit. Der Fetcher schreibt Listenpunkte als eingerückte Zeilen. Der Chunker schneidet Absätze über 1500 Zeichen mit Liste pro Nummer.

**Tech Stack:** Python 3, `html.parser`, pytest (`-m unit`), ChromaDB, RAGAs (`scripts/eval_rag.py`).

**Spec:** `docs/superpowers/specs/2026-11-17-legal-chunking-fix-design.md`

## Global Constraints

- Format-Vertrag Gesetzesdatei: Zeile 1 `## § <n> <Titel> (<Gesetz>)`; `(<n>)` startet einen Absatz; jede andere Zeile setzt den vorherigen Absatz fort; Zeilen mit `(+++` sind Hinweise.
- Hinweis-Section: `§ <n> Hinweis <Gesetz>`; Nummer-Section: `§ <n> Abs. <y> Nr. <z> <Gesetz>`.
- Schnitt pro Nummer erst ab Absatzlänge > 1500 Zeichen (Konstante `LIST_SPLIT_MIN_CHARS = 1500`).
- Jeder Gesetzes-Chunk beginnt mit der Überschriftszeile (wie heute).
- Bei Textverlust: `ValueError` mit `doc.source` und der fehlenden Zeile, Ingest bricht ab.
- Nur Gesetze neu laden (`--only-laws`), BMG-Seiten und Merkblätter bleiben unverändert.
- Unit-Tests: `.venv/bin/python -m pytest -q tests/unit`.

## Review Focus

1. Gesetz **ohne** nummerierte Absätze, aber mit Listenzeilen (z. B. § 7a SGB XI nach dem Neu-Laden) → bleibt ein Chunk, alle Zeilen enthalten. Test in Task 1.
2. Hinweiszeile **zwischen** Absätzen statt am Ende → eigener Hinweis-Chunk, der folgende `(n)` startet wieder normal. Test in Task 1.
3. Verschachtelte Liste (`a)`, `aa)`) in einem Listenpunkt → bleibt beim Listenpunkt der obersten Ebene. Tests in Task 2 und 3.
4. Absatz > 1500 Zeichen **ohne** Liste → bleibt ein Chunk. Test in Task 3.
5. Heutige Einzeilen-Dateien → identische Chunks wie bisher, nur die 8 Hinweis-Chunks kommen dazu. Test in Task 1.

---

### Task 1: Chunker ohne Textverlust (Schritt A)

**Files:**
- Modify: `packages/rag/chunking.py` (`chunk_legal`, Docstring, neue Helfer)
- Test: `tests/unit/test_chunking.py`

**Interfaces:**
- Produces:
  - `_HINT = re.compile(r"^\(\+\+\+")`
  - `_group_law_lines(body: list[str]) -> list[tuple[str, list[str]]]` – Gruppen in Dokumentreihenfolge, Art `"pre" | "absatz" | "hint"`, jeweils mit ihren Zeilen. Fortsetzungszeilen hängen an der laufenden Gruppe; ohne laufende Gruppe bilden sie `"pre"`. Aufeinanderfolgende Hinweiszeilen bilden eine Gruppe.
  - `assert_complete(source: str, body: list[str], chunks: list[Chunk]) -> None` – jede nicht leere Body-Zeile (ohne Rand-Whitespace verglichen) steht in mindestens einem Chunk als ganze Zeile; sonst `ValueError(f"{source}: Zeile fehlt im Chunking: {line[:80]}")`.
  - `chunk_legal` behält Zeileneinrückung (nur `rstrip`, leere Zeilen weg), damit Task 3 Listenebenen erkennt.

- [ ] **Step 1: Failing tests schreiben**

```python
def law(text: str, source="sgb11_37") -> KnowledgeDoc:
    return KnowledgeDoc(collection="care_knowledge", source=source, path=Path("x"), url="u",
                        title="t", as_of="d", doc_type="law", text=text)

H = "## § 37 Pflegegeld (SGB XI)\n"

def test_continuation_line_stays_with_absatz():
    cs = chunk_document(law(H + "(1) Das Pflegegeld beträgt\n  1. 347 Euro,\n  2. 599 Euro.\n(2) Zwei."), "m")
    assert [c.metadata.section for c in cs] == ["§ 37 Abs. 1 SGB XI", "§ 37 Abs. 2 SGB XI"]
    assert "  1. 347 Euro," in cs[0].text and "  2. 599 Euro." in cs[0].text

def test_hint_becomes_own_chunk_at_end_and_between():
    cs = chunk_document(law(H + "(1) Eins.\n(+++ Hinweis: Beträge ab 2025 +++)\n(2) Zwei.\n"), "m")
    assert [c.metadata.section for c in cs] == [
        "§ 37 Abs. 1 SGB XI", "§ 37 Hinweis SGB XI", "§ 37 Abs. 2 SGB XI"]
    assert cs[1].text == H + "(+++ Hinweis: Beträge ab 2025 +++)"

def test_text_before_first_absatz_is_own_chunk():
    cs = chunk_document(law(H + "Vorbemerkung.\n(1) Eins."), "m")
    assert [c.metadata.section for c in cs] == ["§ 37 SGB XI", "§ 37 Abs. 1 SGB XI"]

def test_unnumbered_law_with_list_is_one_chunk():
    cs = chunk_document(law(H + "Personen haben Anspruch auf\n  1. Beratung,\n  2. Hilfe."), "m")
    assert len(cs) == 1 and "  2. Hilfe." in cs[0].text

def test_assert_complete_detects_lost_line():
    cs = chunk_document(law(H + "(1) Eins."), "m")
    with pytest.raises(ValueError, match="sgb11_37"):
        assert_complete("sgb11_37", ["(1) Eins.", "verloren"], cs)

def test_real_laws_lose_nothing_and_gain_only_hints():
    for col in ("legal_knowledge", "care_knowledge"):
        for d in (d for d in load_documents(ROOT / "knowledge" / col) if d.doc_type == "law"):
            cs = chunk_document(d, "m")  # assert_complete runs inside
            hints = [c for c in cs if "Hinweis" in c.metadata.section]
            assert len(hints) <= 1
    care = [c for d in load_documents(ROOT / "knowledge/care_knowledge") if d.doc_type == "law"
            for c in chunk_document(d, "m")]
    assert sum("Hinweis" in c.metadata.section for c in care) == 8
```

Import `assert_complete` aus `rag.chunking`.

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_chunking.py`
Expected: FAIL (ImportError `assert_complete`, danach falsche Sections).

- [ ] **Step 3: `chunk_legal` umbauen**

Überschrift wie heute per `_LAW_HEADING` parsen. Body über `_group_law_lines` gruppieren, je Gruppe ein Chunk mit Text `heading + "\n" + "\n".join(lines)`, Index fortlaufend in Dokumentreihenfolge. Sections: `"pre"` → `§ {num} {law}`, `"absatz"` → `§ {num} Abs. {n} {law}`, `"hint"` → `§ {num} Hinweis {law}`. Gibt es keine Absatz-Gruppe, entsteht wie bisher genau ein Chunk mit allen Zeilen (auch Hinweisen) und Section `§ {num} {law}`. Am Ende `assert_complete(doc.source, body, chunks)`. Docstring des Moduls um den Format-Vertrag ergänzen.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS, inklusive der bestehenden Chunking-Tests.

- [ ] **Step 5: Commit**

```bash
git add packages/rag/chunking.py tests/unit/test_chunking.py
git commit -m "fix(rag): keep every law line when chunking, hints become own chunk"
```

### Task 2: Fetcher schreibt Listen als eingerückte Zeilen

**Files:**
- Modify: `scripts/fetch_knowledge.py` (`_LawParser`, `html_to_law_markdown`, `main`)
- Create: `tests/fixtures/gii_sgb11_37_list.html` (Ausschnitt der echten Seite: Absatz 1 mit `<dl>`, Absatz 3a mit Text nach `</dl>`)
- Test: `tests/unit/test_fetch_knowledge.py`

**Interfaces:**
- Produces: Absätze in der Markdown-Datei können mehrere Zeilen haben. Listenpunkte haben die Form `"  " * tiefe + "<dt-Text> <dd-Text>"`, z. B. `  1. 347 Euro …`, verschachtelt `    a) …`. Text nach `</dl>` beginnt eine neue, nicht eingerückte Zeile. CLI-Option `--only-laws` überspringt alle Einträge mit `doc_type != "law"`.

- [ ] **Step 1: Failing tests schreiben**

```python
LIST_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/gii_sgb11_37_list.html"

def test_list_items_become_indented_lines():
    md = html_to_law_markdown(LIST_FIXTURE.read_bytes().decode("iso-8859-1"), "SGB XI")
    assert "\n  1. 347 Euro für Pflegebedürftige des Pflegegrades 2,\n" in md
    assert "\n  4. 990 Euro für Pflegebedürftige des Pflegegrades 5.\n" in md

def test_no_glued_sentences_after_list():
    md = html_to_law_markdown(LIST_FIXTURE.read_bytes().decode("iso-8859-1"), "SGB XI")
    assert "Hilfsangebote.Die" not in md
    assert "\nDie Beratungsperson soll" in md

def test_nested_list_is_indented_deeper():
    html = ('<span class="jnenbez">§ 1</span><span class="jnentitel">T</span>'
            '<div class="jurAbsatz">(1) Es gilt: <dl><dt>1.</dt><dd><div>Eins: <dl><dt>a)</dt>'
            '<dd><div>klein a</div></dd></dl></div></dd></dl></div>')
    assert html_to_law_markdown(html, "X") == "## § 1 T (X)\n(1) Es gilt:\n  1. Eins:\n    a) klein a\n"
```

Bestehende Tests (`test_law_html_to_markdown`, `test_unnumbered_paragraph_kept_as_one_line`) bleiben unverändert grün.

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_fetch_knowledge.py`
Expected: FAIL (Listen noch inline, `Hilfsangebote.Die` vorhanden).

- [ ] **Step 3: `_LawParser` anpassen**

Im Absatz-Puffer Zeilenumbrüche als Marker setzen: `<dl>` öffnet erhöht die Listentiefe; `<dt>` öffnet schreibt `"\n" + "  " * tiefe`; `</dl>` verringert die Tiefe und schreibt `"\n"`; `<dd>`, `</dd>`, `</div>`, `</p>`, `<br>` schreiben ein Leerzeichen. Beim Schließen des Absatzes den Puffer an `"\n"` teilen, jede Zeile mit `_clean` säubern, Einrückung davor behalten, leere Zeilen weglassen, mit `"\n"` verbinden. `--only-laws` in `main` ergänzen und im Modul-Docstring erwähnen.

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/fetch_knowledge.py tests/unit/test_fetch_knowledge.py tests/fixtures/gii_sgb11_37_list.html
git commit -m "fix(knowledge): keep list structure and sentence breaks when fetching laws"
```

### Task 3: Lange Aufzählungs-Absätze pro Nummer schneiden

**Files:**
- Modify: `packages/rag/chunking.py`
- Test: `tests/unit/test_chunking.py`

**Interfaces:**
- Consumes: `_group_law_lines`, `assert_complete` aus Task 1; Zeilenformat aus Task 2.
- Produces: `LIST_SPLIT_MIN_CHARS = 1500`; `_TOP_ITEM = re.compile(r"^  (?P<nr>\d+[a-z]?|[a-z]{1,2})[.)]\s")` (genau zwei Leerzeichen Einrückung); `_split_absatz(lines: list[str]) -> list[tuple[str | None, list[str]]]` – Paare (Nummer oder `None`, Zeilen inkl. Einleitung).

- [ ] **Step 1: Failing tests schreiben**

```python
def long_list_absatz(n_items=4, item_len=500) -> str:
    items = "\n".join(f"  {i}. " + "x" * item_len + f" Punkt{i}" for i in range(1, n_items + 1))
    return H + "(2) Maßgeblich sind folgende Bereiche:\n" + items + "\n    a) Unterpunkt\nSchlusssatz."

def test_long_list_absatz_split_per_number():
    cs = chunk_document(law(long_list_absatz()), "m")
    assert [c.metadata.section for c in cs] == [f"§ 37 Abs. 2 Nr. {i} SGB XI" for i in range(1, 5)]
    assert all(c.text.startswith(H + "(2) Maßgeblich sind folgende Bereiche:\n  ") for c in cs)
    assert "    a) Unterpunkt" in cs[3].text and cs[3].text.endswith("Schlusssatz.")

def test_short_list_absatz_stays_one_chunk():
    cs = chunk_document(law(H + "(1) Das Pflegegeld beträgt\n  1. 347 Euro,\n  2. 599 Euro."), "m")
    assert len(cs) == 1

def test_long_absatz_without_list_stays_one_chunk():
    cs = chunk_document(law(H + "(1) " + "Wort " * 400), "m")
    assert [c.metadata.section for c in cs] == ["§ 37 Abs. 1 SGB XI"]
```

- [ ] **Step 2: Tests laufen lassen, sie schlagen fehl**

Run: `.venv/bin/python -m pytest -q tests/unit/test_chunking.py`
Expected: FAIL im ersten Test (ein Chunk statt vier).

- [ ] **Step 3: `_split_absatz` implementieren und in `chunk_legal` nutzen**

Nur für Absatz-Gruppen mit Gesamtlänge > `LIST_SPLIT_MIN_CHARS` und mindestens zwei `_TOP_ITEM`-Zeilen. Einleitung = Zeilen vor dem ersten `_TOP_ITEM`. Jeder Listenpunkt nimmt alle folgenden Zeilen bis zum nächsten `_TOP_ITEM` mit (tiefere Einrückung und nicht eingerückter Schlusstext landen so beim letzten Punkt). Chunk-Text = Überschrift + Einleitung + Punkt-Zeilen. Section `§ {num} Abs. {n} Nr. {nr} {law}`. `assert_complete` bleibt unverändert (Einleitung darf mehrfach vorkommen).

- [ ] **Step 4: Tests laufen lassen**

Run: `.venv/bin/python -m pytest -q tests/unit`
Expected: alle PASS.

- [ ] **Step 5: Commit**

```bash
git add packages/rag/chunking.py tests/unit/test_chunking.py
git commit -m "feat(rag): split long enumerated law paragraphs per number"
```

### Task 4: Gesetze neu laden, einbetten, evaluieren

**Files:**
- Modify: `knowledge/*/sgb*.md`, `knowledge/*/sgg*.md` und zugehörige `.meta.yaml` (durch den Fetcher)
- Modify: `docs/rag_eval_results.md`, `tests/rag_evaluation/interpretation.md` (durch `eval_rag.py` bzw. von Hand)

- [ ] **Step 1: Gesetze neu laden**

Run: `.venv/bin/python scripts/fetch_knowledge.py --force --only-laws`
Expected: eine `fetched …`-Zeile pro Gesetz, keine Merkblätter/BMG-Seiten.

- [ ] **Step 2: Diff sichten**

Run: `git diff --stat knowledge/` und `git diff --word-diff knowledge/ | grep -v '^\s*\(\[-\|{+\)\?\s*$' | head -200`
Expected: Änderungen sind Zeilenumbrüche, Einrückung, Leerzeichen und `as_of`. Inhaltliche Gesetzesänderungen werden dem Menschen gemeldet, bevor es weitergeht.

- [ ] **Step 3: Strukturprüfung**

Run: `grep -rnE '[a-zäöüß]\.[A-ZÄÖÜ][a-zäöü]' knowledge/*/sgb*.md knowledge/*/sgg*.md` → keine Treffer außer Abkürzungen. Ein kurzes Skript listet alle Gesetzes-Chunks > 2000 Zeichen; jeder davon darf keine `_TOP_ITEM`-Zeile haben.

- [ ] **Step 4: Ingest**

Run: `.venv/bin/python infra/seed/ingest_knowledge.py`
Expected: `ingest legal_knowledge: {...}` und `ingest care_knowledge: {...}` ohne `ValueError`.

- [ ] **Step 5: RAGAs**

Run: `.venv/bin/python scripts/eval_rag.py --collection care_knowledge --variants with_qt` und dasselbe für `legal_knowledge`.
Expected: neue Zeilen in `docs/rag_eval_results.md`. Faithfulness und Context Recall nicht unter 0.79/0.89 (care) und 0.88/0.93 (legal); Abweichungen bis 0.02 gelten als Rauschen und werden genannt.

- [ ] **Step 6: Commit**

```bash
git add knowledge/ docs/rag_eval_results.md tests/rag_evaluation/interpretation.md
git commit -m "chore(knowledge): refetch laws with list structure, re-run RAG evaluation"
```
