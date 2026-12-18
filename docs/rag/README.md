# RAG in this project: a guide for colleagues

> **The model only answers from texts we have checked, and says so when they are not enough.**

| What | Where |
|---|---|
| Slides (German) | https://claude.ai/artifact/BCGQ5qfFui9re3jd6bJSmm |
| How the RAGAs numbers come about (German, interactive page) | [`../rag_evaluation_explained.html`](../rag_evaluation_explained.html) |
| RAGAs results | [`../rag_eval_results.md`](../rag_eval_results.md) |
| Test set review | [`../../tests/rag_evaluation/REVIEW.md`](../../tests/rag_evaluation/REVIEW.md) |
| Tuning values and their measurement | [`../rag_tuning.md`](../rag_tuning.md) |
| Hybrid search | [`../hybrid_search.md`](../hybrid_search.md) |
| Specification (5.6 chunking, 5.7 RAG, 6.3 sources, 6.14 evaluation) | [specification](../krankenkassenapp_prototyp_gesamtspezifikation_v2.md) |

## RAG in five terms

| Term | Meaning | In this project |
|---|---|---|
| **Chunk** | One piece of text that is searched and cited | one Absatz of a law, or ≈ 800 characters of a leaflet |
| **Embedding** | A vector for a text's meaning | `openai/text-embedding-3-small` via OpenRouter |
| **Retrieval** | Finding the chunks closest to a query | Chroma (cosine) + BM25 keyword search |
| **Fusion** | Merging several hit lists into one | Reciprocal Rank Fusion, top 6 |
| **Grounding** | Every statement of the answer cites a source | `[n]` markers, checked in code |

## 1. Architecture

### Knowledge base

Two Chroma collections, built from Markdown files in [`knowledge/`](../../knowledge/):

| Collection | Use case | Documents | Chunks |
|---|---|---|---|
| `legal_knowledge` | Notice and objection (Story 5) | 14 laws, 1 BMG page, 3 leaflets | 74 |
| `care_knowledge` | Care guidance (Story 6) | 16 laws, 2 BMG pages, 3 leaflets | 147 |

Laws come from gesetze-im-internet.de, info pages from the Federal Ministry of Health (BMG).
The six leaflets are hand-written and fictional. [`knowledge/sources.yaml`](../../knowledge/sources.yaml)
lists every source; each `.md` file has a `.meta.yaml` with `url`, `title`, `as_of` and
`doc_type`.

```mermaid
flowchart LR
    S[sources.yaml] --> F[fetch_knowledge.py<br>HTML → Markdown]
    F --> K[knowledge/*.md<br>+ meta.yaml]
    L[hand-written leaflets] --> K
    K --> C[chunking.py<br>Absatz / 800 characters]
    C --> P[plan_ingest<br>content hash]
    P -->|only new or changed| E[embeddings<br>OpenRouter]
    E --> DB[(Chroma)]
    W[check_knowledge.py<br>weekly] -.->|compares with| LIVE[live pages]
    W -.->|pull request| K
```

### The RAG subgraph

[`packages/rag/graph.py`](../../packages/rag/graph.py) is a LangGraph subgraph. The use case
decides the model role of each step (notice: all steps `PRIVATE_DATA`, because the notice holds
personal data; care: answer `CLOUD_REASONING`, the other steps `CLOUD_STANDARD`).

```mermaid
flowchart LR
    Q[question + history] --> C1[contextualize<br>standalone question]
    C1 --> T[translate_query<br>3 variants<br>+ step-back for legal]
    T --> R[retrieve<br>vector + BM25 per query,<br>in parallel, k = 5]
    R --> F[fuse_and_dedupe<br>RRF c = 60, top 6]
    F --> G{grade_context<br>score ≥ 0.45?<br>LLM grader}
    G -->|enough| A[answer_with_citations<br>citation check]
    G -->|not enough| I[fixed text<br>„insufficient“]
```

Every step writes a line to the RAG view in the chat (variants, hits, scores, decision), so a
demo shows why an answer came out the way it did.

## 2. Chunking: rules and learnings

Code: [`packages/rag/chunking.py`](../../packages/rag/chunking.py).

| Text | Rule | Why |
|---|---|---|
| Law | one chunk per Absatz, heading line in front | answers cite paragraph and Absatz |
| Law hint line `(+++ … +++)` | its own chunk | updated amounts must be findable |
| Absatz > 1,500 characters with a list | one chunk per top-level number, Absatz lead in front | long lists drown the single item |
| Leaflet, BMG page | recursive split, 800 characters, 100 overlap | prose has no legal structure |
| All | no line may be lost (`assert_complete`), else the ingest fails | lost list items went unnoticed before 17 Nov |

`section` metadata („§ 84 Abs. 1 SGG“) names the reference in one piece; the citation, the UI
and the BM25 index use it. Chunk ids are positional (`legal_knowledge:sgg_84:002`).

**Learnings**

1. **Repetition crowds out sources.** Splitting long Absätze per number repeats the lead in
   every part (§ 7a Abs. 1 SGB XI: 798 characters of lead, 70 of content). The parts embed
   almost alike and take several of the 6 slots. Care after the change: context precision
   0.58 → 0.53, recall 0.89 → 0.84. Legal gained with the same change (recall 0.93 → 0.98).
   Open: repeat only the lead's last sentence.
2. **Embeddings do not find numbers.** „§ 84 SGG“, „§ 86 SGG“ and „§ 66 SGG“ embed almost
   alike. Vector search alone missed § 84 SGG, the objection deadline, for the query „§ 84 SGG“.
   BM25 with reference tokens finds 16 of 16 exact references (vector alone: 11). PR #7.
3. **Measure each collection on its own.** The same chunking change helped one and hurt the
   other.

## 3. Evaluation with RAGAs: what we learned

[`scripts/eval_rag.py`](../../scripts/eval_rag.py) runs the real pipeline for every kept test
question and lets a judge model score faithfulness, answer relevancy, context precision and
context recall. The step by step explanation is in
[`rag_evaluation_explained.html`](../rag_evaluation_explained.html).

| Learning | Consequence |
|---|---|
| **Generated test questions are often unusable.** In the human sample 7 of 15 were unrealistic or wrong (page dates, paragraph-only questions, two topics glued together); 27 of 66 kept rows were dropped in total. | A person reviews; 21 questions written by hand in the style of real members; 30 per collection again (spec 8.6 minimum). The handwritten ones still need the owner's review. |
| **A judge of the same model family scores its own family higher** (self-preference). | The judge comes from the other family than the answer model (Google ↔ OpenAI); `--judge-model` overrides. |
| **One run varies by about ±0.02**, because query variants are generated anew each run. | Tuning replays retrieval offline with cached variants (`scripts/rag_tuning_report.py`); RAGAs is for the overall picture. |
| **„Insufficient“ counts in every mean.** 3 instead of 2 such answers move the average. | Read the means together with the number of refusals. |
| **RAGAs stores only means.** | Open: store per-question scores. |
| **The test set ages with the knowledge base.** After the re-fetch on 17 Nov, reference contexts no longer matched the text line by line (only whitespace had changed). | `check_knowledge.py` checks every kept reference context, ignoring whitespace. |

Retrieval measurements that changed settings (December 2026, PRs #4, #6, #7):

| Value | Before | After | Evidence |
|---|---|---|---|
| Score gate | 0.35 | **0.45** | off-topic questions through the gate 13/24 → 6/24, all real questions pass |
| Retrieval of the variants | sequential, 1.82 s | **parallel, 0.43 s** | median of the retrieve step |
| Keyword search | none | **BM25 next to vectors** | exact references 11/16 → 16/16, legal hit rate 0.88 → 0.97 |
| Query translation for legal | on | **stays on** | hit rate 0.88 with, 0.82 without |
| k, top 6, RRF 60 | – | **unchanged** | measured; differences within noise |

## 4. Keeping the knowledge base current

Real-time updates are out of scope (spec, chapter 11). PR #8 adds a weekly check with a person
in the loop.

```mermaid
sequenceDiagram
    participant GH as GitHub workflow (Mondays)
    participant CK as check_knowledge.py
    participant SRC as gesetze-im-internet.de / BMG
    participant PR as Pull request
    actor P as Reviewer
    participant DB as Chroma

    GH->>CK: --update
    CK->>SRC: fetch 33 pages
    CK->>CK: render like the first fetch, compare
    CK->>PR: changed texts + report
    P->>PR: read the diff, the leaflets and test rows it names
    P->>PR: merge
    P->>DB: make knowledge-ingest (only changed chunks)
```

| Check | Finding |
|---|---|
| Upstream | a law or BMG page differs from our copy |
| Inventory | an entry in `sources.yaml` without a file, or a file without an entry |
| Leaflets | `review_after` has passed, or a source of the same collection changed |
| Test sets | a kept reference context no longer occurs in the knowledge base |

```bash
make knowledge-check    # compare, write nothing; exit 1 when someone has to act
make knowledge-update   # write the changed texts, then embed only the changed chunks
```

**Learnings**

1. **Compare what the system reads, not the HTML.** Pages change their layout often; the
   rendered Markdown changes only when the text does.
2. **The content hash makes updates cheap.** Unchanged chunks are skipped; a changed Absatz
   costs a fraction of a cent. Positional chunk ids mean an inserted Absatz re-embeds the ones
   after it; that is still cheap.
3. **Leaflets depend on laws.** They repeat amounts and deadlines, so a changed law flags the
   leaflets of its collection.
4. **Caches age too.** The BM25 index was built once per process; after a re-ingest it would
   have served old texts until a restart. It now checks the chunk hashes once a minute (PR #7).
5. **`as_of` means „our copy last changed“.** The source list shows it as „Stand“. Chunks whose
   text did not change keep their earlier date.

## 5. Changes after the December feedback

All merged on 18 Dec 2026.

| PR | Topic | What changed |
|---|---|---|
| #2 | Crisis filter | crisis words are a hint; the classifier decides |
| #3 | Rate limit | per person and per IP instead of per session |
| #4 | Parallel retrieval | query variants searched at the same time |
| #5 | Light mode | `make up-light` runs the chat without Kafka |
| #6 | RAG tuning | values measured and explained, score gate 0.45 |
| #7, #10 | Hybrid search | BM25 next to the vector search; index refreshes after re-ingest |
| #8 | Knowledge freshness | weekly check against the live sources |
| #11 | Model evaluation | 22 hard cases, cross-family judge, reviewed test sets |

## 6. Open

- New RAGAs run with the reviewed test sets, the cross-family judge and hybrid search.
- Repeat only the lead's last sentence in split Absätze; measure care again.
- LLM reranker as a RAGAs variant (no rerank endpoint on OpenRouter; no local model server).
- Per-question RAGAs scores; stemming for BM25.
- A new embedding model makes all scores incomparable: measure the gate and tuning again.
