# Hybrid search (vector + BM25)

People often type exact references such as „§ 84 SGG“. Embeddings capture meaning, but
„§ 84 SGG“, „§ 86 SGG“ and „§ 66 SGG“ embed almost alike, because the text around the number
is the same. Keyword search scores exact tokens, and a rare token like a paragraph number
weighs a lot.

## How it works

- `packages/rag/keyword.py`: a small Okapi BM25 (k1 = 1.5, b = 0.75, the common defaults),
  German stopwords, no extra dependency.
- **Reference tokens:** „§ 84 Abs. 1 SGG“, „§84 SGG“ and „Paragraf 84 SGG“ also produce the
  tokens `§84`, `§84sgg` and `§84abs1sgg`. „SGB X“ and „SGB XI“ stay apart (`§37sgbx` vs.
  `§37sgbxi`).
- **Index text = section + chunk text.** A law chunk starts with
  „## § 37 Bekanntgabe des Verwaltungsaktes (SGB X)“, with the law in brackets at the end. Only
  the `section` metadata („§ 37 Abs. 2 SGB X“) names the reference in one piece.
- **Reference weight 3:** a reference token counts three times as much as a plain word. BM25
  favours short chunks, so without the weight the short § 85 Abs. 1 beat the long § 85 Abs. 2
  for the query „§ 85 Abs. 2 SGG“.
- `KnowledgeStore.hybrid_query` embeds the query **once** and returns the vector hits and the
  BM25 hits. BM25 hits also carry their **cosine score**, so the score gate and the UI treat
  every hit alike. The BM25 score only orders the keyword list.
- `retrieve` adds one keyword list per query (shown as „… · Stichwortsuche“ in the RAG view).
  `fuse_and_dedupe` fuses all lists with Reciprocal Rank Fusion. RRF works on ranks, so the
  BM25 and cosine scales never have to be calibrated against each other.
- The index is built on the first query per collection from the documents in Chroma (74 legal
  and 147 care chunks: 4 ms and 12 ms to build, < 1 ms per search). At most once a minute
  it reads the chunk ids and content hashes again (metadata only) and rebuilds itself after a
  re-ingest, so `make knowledge-update` needs no API restart.
- Switch: `RAG_HYBRID=false` falls back to vector search only.

## Measurement (2026-12-18)

**A) Exact references** (`scripts/hybrid_search_check.py`, no query translation, k = 5, 6
sources):

| Query | vector only: rank | hybrid: rank |
|---|---|---|
| § 84 SGG | – | 2 |
| Was steht in § 84 SGG? | – | 2 |
| § 66 SGG | 1 | 1 |
| § 86 SGG | 2 | 1 |
| § 78 SGG Vorverfahren | 1 | 1 |
| § 85 Abs. 2 SGG | – | 6 |
| § 37 SGB X | 2 | 1 |
| § 13 Abs. 3 SGB V | – | 3 |
| § 33 SGB V Hilfsmittel | 1 | 1 |
| Paragraf 62 SGG | 1 | 1 |
| § 7a SGB XI | 1 | 1 |
| § 37 SGB XI | 3 | 1 |
| § 45b SGB XI Entlastungsbetrag | 1 | 1 |
| § 39 SGB XI | 1 | 1 |
| § 15 Abs. 3 SGB XI | – | 2 |
| § 18 SGB XI | 1 | 1 |

In the 6 sources: **vector 11/16, hybrid 16/16.** Vector search alone does not find § 84 SGG
(the objection deadline, the most important rule of Story 5) for the query „§ 84 SGG“.

**B) No regression on normal questions:** the 33 test-set questions per collection with
their cached query variants (the cache from `scripts/rag_tuning_report.py`), k = 5, 6
sources. „Relevant“ = the proxy from `docs/rag_tuning.md`.

| Collection | Retrieval | hit rate | precision | MRR |
|---|---|---|---|---|
| legal_knowledge | vector | 0.88 | 0.25 | 0.67 |
| legal_knowledge | hybrid | 0.97 | 0.27 | 0.86 |
| care_knowledge | vector | 0.94 | 0.24 | 0.75 |
| care_knowledge | hybrid | 0.94 | 0.25 | 0.74 |

Legal texts gain clearly: the LLM's paragraph variant („§ 84 SGG Monat“) now hits exactly.
Care stays the same, a difference of 0.01 is one rank in one question.

## Open

- A RAGAs run with hybrid search (answer quality, not only retrieval) is still to do.
  Command: `uv run python scripts/eval_rag.py`.
- No stemming: „Widerspruchsfrist“ does not match „Widerspruch“. Embeddings cover that.
