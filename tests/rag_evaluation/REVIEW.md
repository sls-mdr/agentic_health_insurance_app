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

**Full evaluation (2026-10-31)** ran on the 33 kept rows per collection of these model-reviewed sets. Please record your own review of ~15 rows here (who, date, rows dropped); rerun `scripts/eval_rag.py` afterwards if rows change.
