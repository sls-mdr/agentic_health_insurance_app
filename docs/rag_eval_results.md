# RAG evaluation results (RAGAs)

Metrics: Faithfulness, Answer (Response) Relevancy, LLM Context Precision with reference, LLM Context Recall. Judge LLM: see column; since 2026-12-18 it is taken from another model family than the answer model. `with_qt` = with query translation (multi-query + step-back for legal), `without_qt` = the standalone question only.

| Collection | Variant | n | Faithfulness | Answer relevancy | Context precision | Context recall | Judge | Cost (USD) | Date |
|---|---|---|---|---|---|---|---|---|---|
| care_knowledge | with_qt | 30 | 0.89 | 0.69 | 0.79 | 0.94 | `openai/gpt-4.1-mini` | 0.8611 | 2026-12-18 |
| care_knowledge | without_qt | 30 | 0.86 | 0.69 | 0.77 | 0.92 | `openai/gpt-4.1-mini` | 0.7810 | 2026-12-18 |
| legal_knowledge | with_qt | 30 | 0.86 | 0.78 | 0.71 | 0.97 | `google/gemini-3.5-flash-lite` | 0.3015 | 2026-12-18 |
| legal_knowledge | without_qt | 30 | 0.87 | 0.74 | 0.69 | 0.93 | `google/gemini-3.5-flash-lite` | 0.2680 | 2026-12-18 |

## Re-run 2026-12-18 (table above)

What changed since the November runs:

- the score gate `RAG_MIN_SCORE=0.45` (PR #6),
- hybrid search with BM25 and RRF (PR #7),
- the reworked test sets (PR #11): 30 questions per collection, 21 handwritten ones reviewed;
  that review is a self-review by Claude, see `tests/rag_evaluation/human_review_handwritten.md`,
- a judge from another model family than the answer model.

The new numbers are therefore **not directly comparable** with the November rows. Questions,
judge and retrieval all changed at once.

- **Care knowledge improved clearly:**

  | Metric (with_qt) | Before | After |
  |---|---|---|
  | Faithfulness | 0.74 | 0.89 |
  | Context precision | 0.53 | 0.79 |
  | Context recall | 0.84 | 0.94 |

  Answers that ended as "insufficient": 0 of 30 with query translation, 1 of 30 without.
  The score gate and BM25 keep loosely related chunks out of the 6 slots. This is the
  precision problem described in the chunking section below.
- **Legal knowledge stays at a high level:**

  | Metric | with_qt | without_qt |
  |---|---|---|
  | Faithfulness | 0.86 | 0.87 |
  | Context recall | 0.97 | 0.93 |

  Context precision rose to 0.71 / 0.69. Answers that ended as "insufficient": 0 of 30 with
  query translation, 2 of 30 without.
- **Query translation:**
  - It still helps recall in both collections, though less than in October. Hybrid search
    already finds many lay-language matches.
  - It costs +12 % (legal) and +10 % (care).
  - Decision unchanged: it stays on.
- **Answer relevancy is the weakest metric** (care 0.69). RAGAs generates questions back from
  the answer. Care answers also hold next steps and open questions, so the generated questions
  drift from the original one.
- Total cost of the run: 2.21 USD.

## Interpretation (October run, 33 kept questions per collection)

- **Care knowledge: query translation clearly helps.** Faithfulness rises from 0.63 to 0.79,
  answer relevancy from 0.65 to 0.74 and context recall from 0.82 to 0.89. Without it, 6 of 33
  questions ended as "insufficient" (fixed text, no answer); with it, 2 of 33. Lay questions
  ("Wer hat Recht auf Pflegekasse Beratung?") and the law's wording (§ 7a SGB XI) differ a lot,
  and the extra variants bridge that gap.
- **Legal knowledge: mainly better recall.** Context recall rises from 0.83 to 0.93 (the
  step-back question pulls in the general rules, e.g. § 84 next to § 66 SGG); faithfulness and
  relevancy stay about the same (0.88 / 0.78 vs 0.87 / 0.77). Context precision drops from
  0.64 to 0.59: four queries bring in more loosely related paragraphs. The grader and the
  citation check keep this from reaching the answer.
- **Cost:** query translation adds one rewrite call and up to four extra searches per
  question: +11 % for legal, +26 % for care in these runs (costs include the RAGAs judge
  calls). Care is more expensive overall because its answer uses `CLOUD_REASONING`.
- **Why care faithfulness is lower than legal:** the care answer must also contain the
  rule-based next steps and open questions, which come from the provided facts, not from the
  retrieved chunks; RAGAs counts such sentences as unsupported by the context.
- Decision: query translation stays on for both collections. Chunking was not varied in this
  run (one setting: one chunk per Absatz for laws, 800/100 for prose).
- The test sets are model-reviewed; the human review asked for in design 6.14 is pending
  (`tests/rag_evaluation/REVIEW.md`). The M2a run (10 questions) predates the prompt and
  model changes of M4/M7 and is replaced by this run.

## Chunking change (2026-11-17, with_qt only)

The `with_qt` rows above come from a re-run after the legal chunking fix
(`docs/superpowers/specs/2026-11-17-legal-chunking-fix-design.md`): no lost law lines, hint
lines as own chunks, list items on their own lines, and Absätze over 1500 characters with a
list split per number (each chunk repeats the Absatz lead). The bullets above describe the
2026-10-31 run (care with_qt then: 0.79 / 0.74 / 0.58 / 0.89).

- **Legal knowledge improved:** faithfulness 0.88 → 0.90, context recall 0.93 → 0.98.
- **Care knowledge got worse:** faithfulness 0.79 → 0.74, context precision 0.58 → 0.53,
  context recall 0.89 → 0.84; 3 of 33 answers "insufficient" (was 2). This misses the
  plan's "not worse than before" goal.
- Likely cause: split chunks repeat a long Absatz lead (§ 7a Abs. 1: 798 characters of lead
  vs. 70 per item), so sibling chunks embed almost alike and take several of the 6 slots.
  Part of the drop may be run-to-run noise (query variants are generated per run); RAGAs
  stores no per-question scores to separate the two.
- Next step: keep only the last lead sentence in split chunks and re-run care.
