## Model choice (2026-10-30)

All candidates reached 1.00 on every automatic criterion, so the tie-breakers decided
(German quality from a manual read of answers, then latency, then cost):

| Role | Chosen | Why |
|---|---|---|
| `PRIVATE_DATA` | `openai/gpt-4.1-mini` | Clear German, always "Sie", concise group summaries; ZDR endpoint with tool calling (probe: `zdr`); 3.5 s mean. `mistral-small-3.2` was cheaper but once used "du"; `gpt-5-mini` showed ISO dates and was 4× slower. |
| `CLOUD_STANDARD` | `google/gemini-3.5-flash-lite` | Tied with `gpt-4.1-mini` on accuracy, latency and cost; kept the configured model. |
| `CLOUD_REASONING` | `google/gemini-3.5-flash` | The case set ends care flows before the full answer, so the full care answer was compared by hand (3-turn flow, P005): Gemini followed the "own counseling vs. acting for the person" instruction more explicitly and took 26 s vs 57 s for `gpt-5-mini`; it costs about 4× more per flow (≈ 0.04 vs 0.009 USD). |
