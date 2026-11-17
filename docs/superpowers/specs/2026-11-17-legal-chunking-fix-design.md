# Design: Gesetzes-Chunking ohne Textverlust und mit echten Aufzählungen

**Datum:** 17. November 2026
**Status:** Entwurf zur Freigabe
**Betrifft:** `packages/rag/chunking.py`, `scripts/fetch_knowledge.py`, `knowledge/*/` (Gesetze), Tests

## 1. Absicht

Das RAG soll nur aus der eigenen Wissensbasis antworten. Dafür muss jeder Satz eines Gesetzes
auch wirklich im Index landen, und zwar in einer Form, die das Modell richtig versteht. Heute
verliert der Ingest Text, ohne es zu melden, und Aufzählungen kommen als zusammengeklebter
Fließtext an. Fehlt dem Modell ein Teil der Regel, füllt es die Lücke mit eigenem Wissen.

## 2. Befund (Stand 17.11.2026)

1. **Verlorene Zeilen.** `chunk_legal` behält nur Zeilen, die mit `(n)` beginnen
   (`chunking.py:59`). Hat ein Paragraf nummerierte Absätze, fällt jede andere Zeile weg. Heute
   betrifft das 8 Hinweiszeilen in SGB XI §§ 36–42 (`(+++ Hinweis: Leistungsbeträge … ab dem
   1.1.2025 …)`). Es gibt keine Warnung und keinen Test dafür.
2. **Stiller Vertrag „eine Zeile pro Absatz“.** Der Chunker verlässt sich darauf, dass der
   Fetcher jeden Absatz in genau eine Zeile schreibt. Steht ein Absatz über mehrere Zeilen,
   bleibt nur die erste übrig.
3. **Aufzählungen als Fließtext, Sätze verklebt.** `_LawParser` (`fetch_knowledge.py:42`) fügt
   nur bei öffnenden Tags ein Leerzeichen ein. Listen werden zu `1. 347 Euro … 2. 599 Euro …`,
   und nach einer Liste kleben die Sätze aneinander, z. B. `Hilfsangebote.Die Beratungsperson`
   (§ 37 Abs. 3a SGB XI). Das passiert an 9 Stellen.
4. **Sehr lange Absätze.** Neun Gesetzes-Chunks haben über 2000 Zeichen, der größte 3359
   (§ 14 Abs. 2 SGB XI, eine lange Aufzählung). Das Embedding verschwimmt dadurch.

## 3. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**
- Kein Zeichen eines Gesetzestexts geht beim Chunking verloren. Das wird beim Ingest geprüft
  und ist durch Tests abgesichert.
- Aufzählungen bleiben als Struktur erhalten, und Sätze kleben nicht mehr zusammen.
- Lange Aufzählungs-Absätze werden pro Nummer geschnitten, mit Fundstelle `§ x Abs. y Nr. z`.

**Nicht-Ziele**
- Stabile, lesbare `chunk_id`s (Schwäche 6 der Analyse). Das ist ein eigenes Vorhaben.
- Änderungen am Fließtext-Chunking (Merkblätter, BMG-Seiten).
- Querverweise zwischen Absätzen auflösen.
- `(weggefallen)`-Chunks entfernen.

**Anti-Ziele**
- Ein Ingest, der bei unerwartetem Format still weiterläuft. Dann lieber laut abbrechen.
- Eine schlechtere Faithfulness oder Context Recall in RAGAs als heute
  (`docs/rag_eval_results.md`, `with_qt`).

## 4. Lösungswege

| Weg | Inhalt | Abwägung |
|---|---|---|
| A | Nur `chunk_legal` robust machen | Behebt den Verlust sofort und ändert die Wissensdateien nicht. Verklebte Sätze und Listen-Fließtext bleiben. |
| B | Nur den Fetcher reparieren | Behebt die Struktur. Der Chunker würde Listenzeilen aber weiter verwerfen, B allein macht es also schlimmer. |
| **C** | **Erst A, dann B als eigener Schritt** | **Gewählt.** A ist risikolos und die Voraussetzung für B. B ändert die Wissensbasis und braucht deshalb eine neue Evaluation. |

## 5. Schritt A: Chunker ohne Textverlust

**Format-Vertrag für Gesetzesdateien** (gilt ab jetzt und wird im Docstring von
`chunking.py` festgehalten):
- Zeile 1: `## § <n> <Titel> (<Gesetz>)`
- Eine Zeile, die mit `(<n>)` beginnt, startet einen neuen Absatz.
- Jede andere Zeile gehört zum vorherigen Absatz (Fortsetzung, z. B. ein Listenpunkt).
- Zeilen, die mit `(+++` beginnen, sind Hinweise.

**Verhalten von `chunk_legal`:**
- Fortsetzungszeilen werden mit Zeilenumbruch an den laufenden Absatz angehängt.
- Text vor dem ersten `(n)` (falls vorhanden) wird ein eigener Chunk mit section `§ <n> <Gesetz>`.
- Hinweiszeilen werden **ein eigener Chunk** mit section `§ <n> Hinweis <Gesetz>`, mit
  Überschrift davor wie bei allen Gesetzes-Chunks. *(Meine Entscheidung: Der Hinweis betrifft
  oft mehrere Absätze. Als eigener Chunk wird er bei Fragen nach Beträgen gezielt gefunden.)*
- Paragrafen ohne nummerierte Absätze bleiben unverändert ein einziger Chunk.
- **Vollständigkeitsprüfung:** Nach dem Schneiden muss jede nicht leere Body-Zeile in mindestens
  einem Chunk stehen. Sonst wirft `chunk_legal` einen `ValueError` mit Dateiname und Zeile, und
  der Ingest bricht ab.

**Folgen:** In 8 SGB-XI-Dateien kommt je ein Hinweis-Chunk dazu. Die übrigen Chunks bleiben
gleich, und `plan_ingest` bettet nur die neuen ein.

**Tests** (`tests/unit/test_chunking.py`):
- Eine Fortsetzungszeile landet im richtigen Absatz.
- Eine Hinweiszeile wird ein eigener Chunk mit der erwarteten section.
- Die Vollständigkeitsprüfung schlägt bei einem künstlich verlorenen Text an. Dazu wird die
  Prüfung als eigene Funktion getestet.
- Über alle echten Gesetzesdateien in `knowledge/` geht kein Zeichen verloren.
- Die bestehenden Tests bleiben grün.

## 6. Schritt B: Fetcher mit Listenstruktur, Schnitt pro Nummer

**Fetcher (`_LawParser`):**
- Leerzeichen auch bei schließenden Block-Tags (`dd`, `dt`, `p`, `div`, `br`). Das behebt die
  verklebten Sätze.
- Listenpunkte (`<dl><dt>n.</dt><dd>…</dd></dl>` auf gesetze-im-internet.de) werden als eigene,
  eingerückte Zeilen `  <n>. <Text>` innerhalb des Absatzes geschrieben. Verschachtelte Listen
  (`a)`, `aa)`) werden weiter eingerückt.
- Die genaue HTML-Struktur prüft der Builder an echten Seiten (z. B. § 14 und § 37 SGB XI) und
  legt sie als Fixture unter `tests/fixtures/` ab.

**Chunker:**
- Ist ein Absatz länger als 1500 Zeichen und hat er Listenpunkte der obersten Ebene, wird er pro
  Nummer geschnitten. Jeder Chunk enthält: Überschrift + Einleitungstext des Absatzes (alles vor
  dem ersten Listenpunkt) + den Listenpunkt samt Unterpunkten. Die section lautet
  `§ <n> Abs. <y> Nr. <z> <Gesetz>`. Text nach der Liste wird an den letzten Listenpunkt
  angehängt. *(Meine Entscheidung: 1500 Zeichen liegt knapp unter den heutigen Ausreißern und
  über dem Median von 790. Kurze Aufzählungen wie die Pflegegeld-Beträge bleiben zusammen.)*
- Die Vollständigkeitsprüfung aus A gilt weiter. Der Einleitungstext darf mehrfach vorkommen.

**Neu laden:**
- Nur die Gesetze werden mit `--force` neu geladen, nicht die BMG-Seiten. Der Fetcher bekommt
  dafür eine Option `--only-laws`.
- Inhaltliche Gesetzesänderungen seit dem 30.10.2026 kommen damit herein, und `as_of` wird
  aktualisiert. Der Diff der Wissensdateien wird vor dem Commit gesichtet.
- Danach Ingest über `infra/seed/ingest_knowledge.py` (läuft auch in `migrate_and_seed.py`
  beim Start) und ein RAGAs-Lauf (`scripts/eval_rag.py`) für beide Collections
  mit `with_qt`. Die Ergebnisse kommen als neue Zeilen in `docs/rag_eval_results.md`. Kosten
  laut letztem Lauf: rund 1,30 USD.

**Tests** (`tests/unit/test_fetch_knowledge.py`, `test_chunking.py`):
- Eine Fixture mit Liste ergibt eingerückte Zeilen ohne verklebte Sätze.
- Ein langer Listen-Absatz wird pro Nummer geschnitten, mit Einleitungstext und den richtigen
  sections.
- Ein kurzer Listen-Absatz bleibt ein Chunk.

## 7. Reihenfolge und Abnahme

1. Schritt A mit Tests, Ingest, Commit. Abnahme: Die Hinweis-Chunks sind in Chroma, und alle
   Tests sind grün.
2. Schritt B mit Tests, Neu-Laden, Diff-Sichtung, Ingest, RAGAs-Lauf, Commit. Abnahme:
   keine verklebten Sätze mehr (Regex-Check), kein Gesetzes-Chunk über 2000 Zeichen außer
   Absätzen ohne Liste, RAGAs nicht schlechter als heute (Anti-Ziel).

## 8. Dem Builder überlassen

- Wie die Vollständigkeitsprüfung genau implementiert wird (Zeilen-Mengen oder Zeichenzählung).
- Wie der Chunker Listenpunkte erkennt (Regex auf führende Einrückung + `\d+\.` / `[a-z]\)`).
- Ob die 1500-Zeichen-Grenze eine Konstante oder eine Einstellung ist.
