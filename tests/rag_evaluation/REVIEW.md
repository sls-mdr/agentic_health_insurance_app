# RAGAs test set review (design 6.14)

Test sets were generated with `scripts/generate_testset.py` (RAGAs 0.4.3 `TestsetGenerator`,
`generate_with_chunks` on the same chunks that are stored in Chroma; generator LLM
`CLOUD_STANDARD`, prompts adapted to German).

| Collection | Generated | Reviewed | Dropped (`keep: false`) | Kept |
|---|---|---|---|---|
| legal_knowledge | 36 | 15 | 3 | 33 |
| care_knowledge | 36 | 15 | 3 | 33 |

**Status: model-reviewed, human review pending.** The first 15 rows of each file were
checked by Claude (the implementing agent) against the knowledge texts: is the question
answerable from the corpus, is the reference correct, is it a question a member would ask.
Design 6.14 asks the project owner to review ~15 rows; until then `reviewed: true` means
"model-reviewed".

## Dropped rows

| Row | Reason |
|---|---|
| legal_knowledge-001 | reference says the topic only appears as a heading |
| legal_knowledge-006 | garbled question with a wrong premise |
| legal_knowledge-007 | asks for the web page's "as of" date, not a member question |
| care_knowledge-003 | English question referring to "the text" |
| care_knowledge-007 | asks for the web page's "as of" date |
| care_knowledge-012 | asks for the web page's "as of" date |

Note: the first care set picked up image copyright captions from the BMG page; the extractor now drops figures/credits and the set was regenerated.

**Review 2026-12-18:**

1. Sample of 15 kept rows ([`human_review.md`](human_review.md)): Claude pre-filled it, the
   project owner confirmed the 7 rejections (legal 002, 003, 029, 032; care 025, 026, 032).
2. Screening of the other kept rows with the same criteria: 20 more rows dropped
   (administrative questions, outside the domain, paragraph-only questions, glued topics),
   confirmed by the project owner. `review_note` gives the reason per row.
3. 21 handwritten replacement questions (`synthesizer: handwritten`, ids 101 ff.), written by
   Claude in the style of real member questions; references only from the knowledge texts,
   reference contexts are the exact Chroma chunks. Reviewed 2026-12-18 in
   [`human_review_handwritten.md`](human_review_handwritten.md): a **self-review by Claude**
   at the owner's request (the human-review rule was waived for this step), 21 of 21 passed.
   An independent human check of these rows is still worth doing.

| Collection | Generated | Dropped | Handwritten | Kept |
|---|---|---|---|---|
| legal_knowledge | 36 | 16 | 10 | 30 |
| care_knowledge | 36 | 17 | 11 | 30 |

Results before 2026-12-18 used the old sets and cannot be compared one to one with later runs.

**Judge:** from 2026-12-18 `scripts/eval_rag.py` takes the RAGAs judge from another model
family than the answer model (care answers: Google → judge OpenAI; legal answers: OpenAI →
judge Google), to avoid self-preference bias. `--judge-model` overrides it.

**Full evaluation (2026-10-31)** ran on the 33 kept rows per collection of these model-reviewed sets. Please record your own review of ~15 rows here (who, date, rows dropped); rerun `scripts/eval_rag.py` afterwards if rows change.
