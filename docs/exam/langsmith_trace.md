# Reading a LangSmith trace

Two real traces of the lite app, recorded on 19 December 2026 with `openai/gpt-4.1-mini`, and
how to read them. Both conversations used the same two questions from **P103 Emma Clarke**
(fictional): the first one ran into a bug, which the trace made visible; the second one ran
after the fix.

## Where to find traces

| What | Value |
|---|---|
| Workspace | LangSmith EU, <https://eu.smith.langchain.com> |
| Project | `appointments-hamburg-local`, named after `LANGSMITH_AGENT_ID` + `LANGSMITH_AGENT_ENVIRONMENT` |
| Switch on | `.env`: `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY`; or the toggle on the developer page |
| Find a conversation | filter by metadata `thread_id` (`<person>:<session>`); the *Threads* tab groups all turns of one conversation |

One **trace** is one call of the graph: a user message, or the answer to a confirmation. A
conversation is therefore several traces. In the app the top run is called `LangGraph`; in the
examples below it is called `chat_turn` (set by the recording script).

## How to read the tree

```
[chain] chat_turn          ← root: one graph call; total time, tokens and cost of the turn
  [chain] agent            ← a LangGraph node (our function)
    [llm] ChatOpenAI       ← the model call inside it: prompt, tool schemas, answer, tokens, cost
    [chain] route          ← the conditional edge: tool calls → prepare, else END
  [chain] prepare          ← validates tool calls, builds confirmations
  [chain] confirm          ← interrupt() when a confirmation is needed
  [chain] tools            ← runs approved calls; output = ToolMessage with JSON
```

- **Run types:** `chain` = a node or the graph, `llm` = a model call. Our tools run inside the
  `tools` node, so they show up as its output, not as separate `tool` runs.
- **Read from top to bottom:** the order is the order of execution. Every `agent` → `prepare`
  → `confirm` → `tools` block is one *tool round*; the last `agent` without tool calls writes
  the answer.
- **Click a run** to see *Input* and *Output*. On `ChatOpenAI` that is the full message list
  sent to the model (system prompt, history, tool results) and the reply with `tool_calls`.
- **Columns:** latency, tokens (prompt / completion), cost (OpenRouter reports it), status
  (`success`, `error`, `interrupted`).

## Example 1: the working conversation

### Turn 1: "Which GP practices near my home speak English?"

```
[chain] chat_turn 5.30s  tokens=3920  cost=$0.00109
  [chain] agent 1.43s
    [llm] ChatOpenAI 1.39s  1127/12 tokens        tool_calls: get_profile_context {}        ①
    [chain] route
  [chain] prepare 0.00s   approved_calls: {call_E3Xk…: {}}                                  ②
  [chain] confirm 0.00s   pending: []
  [chain] tools 0.03s     → {"starts": ["home","work"], "has_car": false,
                             "facts": {"preferred_language": "en"}, …}                       ③
  [chain] agent 1.19s
    [llm] ChatOpenAI 1.18s  1181/24 tokens
          tool_calls: search_practices {"specialty": "general_practice", "language": "en"}  ④
    [chain] route
  [chain] prepare 0.00s   approved_calls: {call_UPX8…: {specialty…, language…}}
  [chain] confirm 0.00s
  [chain] tools 0.03s     → {"specialty": "general_practice", "practices": [3 practices]}
  [chain] agent 2.25s
    [llm] ChatOpenAI 2.24s  1465/111 tokens
          text: "I found three general practice (GP) clinics near your home …"            ⑤
    [chain] route         → END
```

① **The model decides on its own** to read the profile first: where can she start, does she
  have a car, which facts are stored. Note the prompt size: about 1100 tokens before any
  conversation, mostly the system prompt and the seven tool schemas.

② **No confirmation needed:** reading tools go straight through `prepare` and `confirm` (0.00s,
  `pending: []`). They still pass through both nodes, so every call is checked the same way.

③ **Tool result as JSON.** The model gets codes and data, not prose. `has_car: false` is why
  later answers never offer the car.

④ **Function calling:** the model fills the arguments from the JSON schema. "GP" became the
  canonical key `general_practice`, "speak English" became `language: "en"`.

⑤ **The answer** comes from the tool result: three practices, nearest first. Completion tokens
  rise (111) because now the model writes text.

### Turn 2: "How long does it take me to get to the first one from home?"

```
[chain] chat_turn 1.53s  tokens=1624  cost=$0.00026
  [chain] agent 1.44s
    [llm] ChatOpenAI 1.40s  1597/27 tokens
          tool_calls: calculate_travel_options {"practice_ids": ["PR-GP-04"], "start": "home"}  ⑥
    [chain] route
  [chain] prepare 0.02s   pending: [{kind: "external_transfer",
                            summary: "To do this I need to send your details to an external
                            service: start home (rounded: 53.556, 9.930) and location of 1
                            practices to Transitous, OSRM, without names or addresses.
                            Do you agree?"}]                                                 ⑦
  [chain] confirm 0.01s   status: interrupted                                               ⑧
```

⑥ **Context from the conversation:** "the first one" is resolved to `PR-GP-04` from the
  previous turn, which is in the checkpointed state.

⑦ **The confirmation text is built in code** (`prepare`), from a fixed template, with the
  rounded coordinates that would really be sent. The model did not write it.

⑧ **`interrupted` is not an error:** the graph stopped at `interrupt()` and saved its state.
  The trace ends here; the app shows the dialog.

### Turn 3: the click on "Yes"

```
[chain] chat_turn 2.14s  tokens=1834  cost=$0.00034
  input: {"resume": {"approve": true}}                                                       ⑨
  [chain] confirm 0.01s   approved_calls: {call_4HA9…: {practice_ids: ["PR-GP-04"], start: "home"}}
                          travel_consent: {home: true}                                      ⑩
  [chain] tools 0.50s     → {"options": [{"practice_id": "PR-GP-04", "legs": [
                               {"mode": "transit", "status": "unavailable", "duration_min": null},
                               {"mode": "bike", "status": "ok", "duration_min": 8},
                               {"mode": "foot", "status": "ok", "duration_min": 12}]}],
                             "partial": true}                                                ⑪
  [chain] agent 1.59s
    [llm] ChatOpenAI 1.57s  1782/52 tokens
          text: "… about 8 minutes by bike or 12 minutes on foot. Unfortunately, public
                transit travel time is currently unavailable …"                             ⑫
```

⑨ **A new trace starts with the resume value**, not with a user message. The graph continues
  inside `confirm`, exactly where it stopped.

⑩ **Consent is remembered** per start location for this conversation, so the next travel
  question from home will not ask again.

⑪ **Real external data:** 0.50s for the calls to Transitous and OSRM. There is no car leg
  (no car). Public transport is `unavailable`: for 0.9 km Transitous returns only a direct
  walk and no itinerary, so the app shows "not computable" instead of guessing a number.

⑫ **The model reports honestly** what the tool returned, including the missing value.

**The whole conversation:** 3 traces, 7,378 tokens, about **$0.0017**, about 9 s of which
the model takes about 8 s.

## Example 2: the trace that showed a bug

The same first question, before commit `2ed2f8c`:

```
[chain] chat_turn 10.23s  tokens=8194  cost=$0.00179                                         ⓐ
  agent → get_profile_context
  agent → search_practices {"specialty": "general_practice", "language": "en"}
  tools → {"error": "unknown_specialty",
           "specialties": ["general_practice", "orthopedics", …]}                           ⓑ
  agent → search_practices {"specialty": "general_practice", "language": "en"}               ⓒ
  tools → {"error": "unknown_specialty", …}
  agent → search_practices {"specialty": "general_practice", "language": "en"}
  tools → {"error": "unknown_specialty", …}
  agent → search_practices {"specialty": "general_practice", "language": "en"}
  tools → {"error": "unknown_specialty", …}
  agent → text: "It appears there is a persistent issue with searching for general
                 practice …"                                                                ⓓ
```

ⓐ **The numbers give it away:** twice the time and twice the tokens of the working run for
  the same question.

ⓑ **The error contradicts itself:** it rejects `general_practice` and lists it as valid. The
  synonym matcher knew "general practice" with a space, but not its own key with an
  underscore.

ⓒ **Identical tool calls in a row** are the typical sign of a loop: the model has no other
  option and retries.

ⓓ **The round limit worked:** after the last round the model answered without tools instead of
  looping on. A user would only have seen "there is a technical issue"; the trace showed the
  cause in one look.

Fix: `match_specialty` now accepts its own keys, with a test
(`tests/unit/appointments/test_seed.py::test_match_specialty_accepts_its_own_keys`).

## What to look for in a trace

| Look at | Healthy | Warning sign |
|---|---|---|
| Tool calls per turn | 1–3, each different | the same call several times (loop) |
| Tool output | data or a code the model can act on | an error the model cannot fix |
| `confirm` | `pending: []` for reads, `interrupted` before writes and transfers | a write tool in `tools` without an earlier `interrupted` |
| Prompt tokens | grow slowly per round | jump: large tool results or long history |
| Latency | model calls 1–3 s, tools < 1 s | tools several seconds: external service slow |
| Final answer | based on the last tool output | claims something no tool returned |

## Privacy in traces

The trace contains the conversation and tool results. Before anything leaves the app, an
anonymizer masks insurance numbers, IBANs, e-mail addresses and phone numbers
([`tracing.py`](../../packages/observability/tracing.py)). Coordinates appear only rounded to
three decimals (about 100 m). The demo persons are fictional.
