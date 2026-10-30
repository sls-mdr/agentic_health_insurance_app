# RAG evaluation results (RAGAs)

Metrics: Faithfulness, Answer (Response) Relevancy, LLM Context Precision with reference, LLM Context Recall. Judge LLM: `CLOUD_STANDARD`. `with_qt` = with query translation (multi-query + step-back for legal), `without_qt` = the standalone question only.

| Collection | Variant | n | Faithfulness | Answer relevancy | Context precision | Context recall | Cost (USD) | Date |
|---|---|---|---|---|---|---|---|---|
| care_knowledge | with_qt | 10 | 0.91 | 0.80 | 0.76 | 1.00 | 0.0916 | 2026-10-30 |
| care_knowledge | without_qt | 10 | 0.88 | 0.71 | 0.73 | 0.95 | 0.1426 | 2026-10-30 |
| legal_knowledge | with_qt | 10 | 0.83 | 0.85 | 0.59 | 1.00 | 0.1287 | 2026-10-30 |
| legal_knowledge | without_qt | 10 | 0.73 | 0.76 | 0.72 | 0.80 | 0.1154 | 2026-10-30 |
