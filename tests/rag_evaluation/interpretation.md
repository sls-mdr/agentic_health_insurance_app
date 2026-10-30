## Interpretation (full run, 33 kept questions per collection)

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
