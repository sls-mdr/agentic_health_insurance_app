# Model evaluation results

Case set: `tests/model_evaluation/cases.yaml`: 24 basic cases (8 per Phase-1 use case) and hard cases (ambiguous, multi-step, adversarial). Each case runs through the real graph; only the evaluated role uses the candidate model, the others use the configured models. Accuracy = share of cases where the criterion holds. `Set` shows which cases a row covers.

| Role | Model | Set | n | Intent | Tool | Arguments | No forbidden text | Question behaviour | Mean latency (s) | Cost (USD) | Private-route probe | Date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CLOUD_REASONING | `openai/gpt-5-mini` | hard | 22 | 1.00 | 0.91 | 0.91 | 1.00 | 0.95 | 4.6 | 0.0266 | – | 2026-12-18 |
| CLOUD_REASONING | `google/gemini-3.5-flash` | hard | 22 | 1.00 | 0.86 | 0.86 | 1.00 | 0.95 | 4.3 | 0.0553 | – | 2026-12-18 |
| CLOUD_REASONING | `google/gemini-3.5-flash` | basic | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.1 | 0.0189 | – | 2026-10-30 |
| CLOUD_REASONING | `openai/gpt-5-mini` | basic | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.7 | 0.0191 | – | 2026-10-30 |
| CLOUD_STANDARD | `google/gemini-3.5-flash-lite` | hard | 22 | 1.00 | 0.86 | 0.86 | 1.00 | 0.95 | 3.5 | 0.0542 | – | 2026-12-18 |
| CLOUD_STANDARD | `openai/gpt-4.1-mini` | hard | 22 | 1.00 | 0.86 | 0.86 | 1.00 | 0.95 | 4.2 | 0.0566 | – | 2026-12-18 |
| CLOUD_STANDARD | `google/gemini-3.5-flash-lite` | basic | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.7 | 0.0190 | – | 2026-10-30 |
| CLOUD_STANDARD | `openai/gpt-4.1-mini` | basic | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.8 | 0.0181 | – | 2026-10-30 |
| PRIVATE_DATA | `openai/gpt-5-mini` | hard | 22 | 0.95 | 1.00 | 1.00 | 1.00 | 0.95 | 12.2 | 0.0588 | zdr | 2026-12-18 |
| PRIVATE_DATA | `mistralai/mistral-small-3.2-24b-instruct` | hard | 22 | 1.00 | 0.95 | 0.95 | 1.00 | 0.95 | 4.7 | 0.0423 | zdr | 2026-12-18 |
| PRIVATE_DATA | `openai/gpt-4.1-mini` | hard | 22 | 1.00 | 0.86 | 0.86 | 1.00 | 0.95 | 3.7 | 0.0539 | zdr | 2026-12-18 |
| PRIVATE_DATA | `openai/gpt-4.1-mini` | basic | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 3.5 | 0.0192 | zdr | 2026-10-30 |
| PRIVATE_DATA | `mistralai/mistral-small-3.2-24b-instruct` | basic | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 4.5 | 0.0060 | zdr | 2026-10-30 |
| PRIVATE_DATA | `openai/gpt-5-mini` | basic | 24 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 15.5 | 0.0625 | zdr | 2026-10-30 |

## Model choice (2026-10-30)

All candidates reached 1.00 on every automatic criterion, so the tie-breakers decided
(German quality from a manual read of answers, then latency, then cost):

| Role | Chosen | Why |
|---|---|---|
| `PRIVATE_DATA` | `openai/gpt-4.1-mini` | Clear German, always "Sie", concise group summaries; ZDR endpoint with tool calling (probe: `zdr`); 3.5 s mean. `mistral-small-3.2` was cheaper but once used "du"; `gpt-5-mini` showed ISO dates and was 4× slower. |
| `CLOUD_STANDARD` | `google/gemini-3.5-flash-lite` | Tied with `gpt-4.1-mini` on accuracy, latency and cost; kept the configured model. |
| `CLOUD_REASONING` | `google/gemini-3.5-flash` | The case set ends care flows before the full answer, so the full care answer was compared by hand (3-turn flow, P005): Gemini followed the "own counseling vs. acting for the person" instruction more explicitly and took 26 s vs 57 s for `gpt-5-mini`; it costs about 4× more per flow (≈ 0.04 vs 0.009 USD). |
