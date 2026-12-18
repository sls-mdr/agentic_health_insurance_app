# RAG tuning values and why they are set this way

The RAG pipeline (`packages/rag/graph.py`) has five tuning values. This page shows where each
one comes from and what the measurement says about it.

| Value | Setting | Where |
|---|---|---|
| Score threshold before the LLM grader | **0.45** (was 0.35) | `RAG_MIN_SCORE`, `grade_context` |
| Hits per query | **k = 5** | `RagRequest.k_per_query` |
| Sources after fusion | **top 6** | `RagRequest.final_k` |
| RRF constant | **60** | `rag.fusion.reciprocal_rank_fusion(k=60)` |
| Query translation | **on** for both collections | `RagRequest.use_translation` |

## How it was measured

`scripts/rag_tuning_report.py` (reproducible, about 0.03 USD):

1. `collect` takes every kept question of the RAGAs test sets (33 per collection), creates the
   query variants once with the real `translate_query` prompt and model, and stores the top 10
   Chroma hits per query in `tests/rag_evaluation/tuning_hits.json`. It does the same for
   6 lay questions per collection (demo-script style), 5 health-insurance questions that the
   knowledge base does **not** cover ("near") and 12 off-topic questions.
2. `report` replays `retrieve → fuse_and_dedupe → score gate` offline for many settings. All
   settings therefore see the same query variants, so variant noise cannot decide a comparison.

A hit counts as **relevant** if at least 60 % of its words occur in one of the question's
reference contexts. This is a proxy for "the chunk the question was written from", not a
RAGAs metric. It is strict: a different paragraph that also answers the question counts as
irrelevant. Absolute precision values are therefore low (≈ 0.25). Use them to compare settings,
not as a quality score.

Measured on 2026-12-18 with `openai/text-embedding-3-small`. **A new embedding model needs a
new run**, because cosine scores are not comparable between models.

## 1. Score threshold: 0.35 → 0.45

`grade_context` asks the LLM grader only if at least one fused hit reaches the threshold.
Otherwise the fixed "insufficient" text is shown without a model call.

Best fused score per question:

| Collection | Questions | n | min | median | max |
|---|---|---|---|---|---|
| legal | test set | 33 | 0.60 | 0.74 | 0.83 |
| legal | lay | 6 | 0.60 | 0.67 | 0.76 |
| legal | near (not covered) | 5 | 0.49 | 0.60 | 0.76 |
| legal | off-topic | 12 | 0.27 | 0.38 | 0.50 |
| care | test set | 33 | 0.64 | 0.76 | 0.84 |
| care | lay | 6 | 0.66 | 0.75 | 0.81 |
| care | near (not covered) | 5 | 0.49 | 0.55 | 0.67 |
| care | off-topic | 12 | 0.20 | 0.37 | 0.48 |

Questions that pass the gate:

| Threshold | legal test set | legal lay | legal off-topic | care test set | care lay | care off-topic |
|---|---|---|---|---|---|---|
| 0.30 | 33/33 | 6/6 | 7/12 | 33/33 | 6/6 | 8/12 |
| 0.35 (old) | 33/33 | 6/6 | 7/12 | 33/33 | 6/6 | 6/12 |
| 0.40 | 33/33 | 6/6 | 6/12 | 33/33 | 6/6 | 5/12 |
| **0.45 (new)** | 33/33 | 6/6 | **4/12** | 33/33 | 6/6 | **2/12** |
| 0.50 | 33/33 | 6/6 | 1/12 | 33/33 | 6/6 | 0/12 |
| 0.55 | 33/33 | 6/6 | 0/12 | 33/33 | 6/6 | 0/12 |

Good and bad hits (best hit per question, from the report):

| Question | Kind | Best score | Best hit |
|---|---|---|---|
| Kann ich gegen die Ablehnung meiner Reha vorgehen? | lay, legal | 0.60 | "Begründung" (Merkblatt) |
| Meine Mutter kommt allein nicht mehr zurecht. Was kann ich tun? | lay, care | 0.69 | § 37 Abs. 1 SGB XI |
| Wobei können DiPA helfen? | test set, care | 0.64 | Angebote zur Unterstützung im Alltag (relevant) |
| Übernimmt die Krankenkasse eine professionelle Zahnreinigung? | near, legal | 0.60 | § 13 Abs. 2 SGB V (wrong topic) |
| Wie hoch ist das Elterngeld? | near, care | 0.54 | § 37 Abs. 1 SGB XI (wrong topic) |
| Wie kündige ich meinen Handyvertrag? | off-topic, legal | 0.50 | "Rechtsbehelfsbelehrung" |
| Wie hoch ist der Rundfunkbeitrag? | off-topic, care | 0.48 | § 43 Hinweis SGB XI |

What this means:

- **0.35 was too low to filter much.** Half or more of the off-topic questions passed it and
  needed the LLM grader. Words like "Frist", "Beitrag" or "Kasse" give off-topic questions
  scores up to 0.50.
- **0.45 keeps a margin of 0.15** below the weakest real question (0.60) and stops most
  off-topic questions before the grader. 0.50 would filter even more, but the margin would
  shrink to 0.10. The test set questions were generated from the chunks and share their wording,
  so their scores are optimistic. The lay questions are a better guide, and they start at 0.60.
- **The gate cannot catch "near" questions** (0.49–0.76). "Zahnreinigung" lands on § 13 SGB V
  because the words are close. Only the LLM grader can tell that the topic is missing. The
  gate saves a grader call. The grader does the real check.
- **A missed real question costs more than a grader call** (≈ 0.0002 USD). That is why the
  threshold sits closer to the off-topic side than to the in-domain side.

## 2. k = 5 per query, top 6 after fusion

| Collection | k | final_k | hit rate | precision | MRR |
|---|---|---|---|---|---|
| legal | 3 | 6 | 0.91 | 0.26 | 0.72 |
| legal | **5** | **6** | 0.88 | 0.25 | 0.67 |
| legal | 5 | 8 | 0.91 | 0.20 | 0.68 |
| legal | 10 | 6 | 0.88 | 0.22 | 0.69 |
| care | 3 | 6 | 0.91 | 0.23 | 0.73 |
| care | **5** | **6** | 0.94 | 0.24 | 0.73 |
| care | 5 | 8 | 0.94 | 0.18 | 0.73 |
| care | 10 | 6 | 0.94 | 0.25 | 0.69 |

(full grid in the report; hit rate = share of questions with at least one relevant hit among
the sources)

- **final_k = 6** is the knee: 4 sources lose hit rate (legal 0.85, care 0.88), 8 sources
  gain at most one question but lower precision (0.20) and send a third more context tokens to
  the answer model.
- **k = 5** gives every query (up to 5 per question) a chance to bring in its best few chunks.
  The pool is up to 25 hits, and fusion picks 6. Between k = 3, 5 and 10 the hit rates differ
  by one question out of 33 (0.03). That is within the run-to-run noise of the query variants:
  between two `collect` runs, legal/with-QT moved from 0.94 to 0.88. So k = 5 stays. It
  is not better than 3 in this data, just as good with more room for variants that rank
  the relevant chunk 4th or 5th.

## 3. RRF constant 60

Reciprocal Rank Fusion scores a chunk with Σ 1/(c + rank) over all queries. The constant `c`
controls how much the top ranks dominate. Cormack, Clarke and Büttcher (2009, "Reciprocal Rank
Fusion outperforms Condorcet and individual Rank Learning Methods") found `c = 60` to work well
across collections without tuning. It became the common default.

| Collection | RRF c | hit rate | MRR |
|---|---|---|---|
| legal | 1 | 0.88 | 0.73 |
| legal | 10 | 0.88 | 0.68 |
| legal | **60** | 0.88 | 0.67 |
| care | 1 | 0.94 | 0.75 |
| care | 10 | 0.94 | 0.73 |
| care | **60** | 0.94 | 0.73 |

The constant does **not change which 6 chunks are chosen** (hit rate and precision stay the
same). It only changes their order. A small constant puts the first relevant chunk slightly
higher (MRR). The answer model sees all six sources, so the order only decides the source
numbers `[1]…[6]`. We keep the published default rather than tune a value that has no
effect on the answer's context.

## 4. Query translation for the legal collection

The RAGAs run showed lower context precision with query translation (0.64 → 0.60) and
much higher recall (0.83 → 0.98). The feedback suggested turning it off for legal texts.

| Collection | QT | hit rate | precision | MRR |
|---|---|---|---|---|
| legal | on | 0.88 | 0.25 | 0.67 |
| legal | off | 0.82 | 0.25 | 0.71 |
| care | on | 0.94 | 0.24 | 0.73 |
| care | off | 0.85 | 0.25 | 0.74 |

**Decision: keep it on.** Without query translation, 2 of 33 legal questions (6 % of the set)
lose every relevant chunk. With it, precision in this proxy stays the same (0.25 vs. 0.25).
The precision drop in RAGAs comes from the step-back question, which pulls in general rules
such as § 84 SGG next to § 66 SGG. For an objection, that general rule is often exactly what
the person needs. A missing paragraph leads to a wrong or "insufficient" answer. An extra,
loosely related paragraph is filtered by the grader and the citation check. The cost is one
`translate_query` call (≈ 0.0003 USD, measured) and, with the parallel retrieval (PR #4), little
extra latency.

## 5. Reranker: not now

Section 3 of the report shows why a reranker is attractive: within the domain, the cosine
scores of relevant and irrelevant hits overlap almost completely (legal: median 0.67 vs. 0.61,
care: 0.69 vs. 0.67). The embedding score cannot sort the six best chunks reliably. A
cross-encoder that reads question and chunk together could.

It is not built in this step because:

- OpenRouter has no rerank endpoint. A cross-encoder means either a second provider with its
  own key and data-protection review (Cohere, Jina), or a local model (e.g. `bge-reranker-v2-m3`,
  ≈ 570 MB). The spec rules out a local model server (Spec 1.1, 7.1).
- An LLM reranker over the existing gateway (one call that picks 6 of up to 25 chunks) fits
  the architecture, but it adds a call per question. It should be judged with RAGAs, not
  with this proxy.

Suggested next step (Phase 4, together with hybrid search): an LLM listwise reranker as a
RAGAs variant `with_qt_rerank`, compared on context precision and faithfulness.

## Re-running

```bash
make up-light                                          # Chroma with the knowledge base
uv run python scripts/rag_tuning_report.py collect     # ≈ 0.03 USD, overwrites the cache
uv run python scripts/rag_tuning_report.py report      # tables, offline
```
