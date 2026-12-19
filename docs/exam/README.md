# Sprint 3 exam: everything in one place

> **The exam project is "Appointments Hamburg": an agent that books doctor's appointments with
> real travel times. It is the appointment use case of this repo, exported as a standalone app.**

| What | Where |
|---|---|
| Task text (Turing College, project 135) | exam repo [`135.md`](https://github.com/TuringCollegeSubmissions/smeder-AE.3.6/blob/main/135.md) |
| Exam repo (submission) | https://github.com/TuringCollegeSubmissions/smeder-AE.3.6 |
| README of the exam repo (English, organised by the task requirements) | [`../../exam/README.md`](../../exam/README.md) |
| Review preparation: talking points per evaluation criterion, likely questions | [`review_prep.md`](review_prep.md) |
| Live demo for the review (15 min, English) | [`demo_exam.md`](demo_exam.md) |
| Reading a LangSmith trace: two real traces, annotated (one found a bug) | [`langsmith_trace.md`](langsmith_trace.md) |
| Evaluation report (DeepEval + own scorer) | [`../evaluation_report.md`](../evaluation_report.md) |
| LLM critique and our response | [`../llm_critique.md`](../llm_critique.md) |
| Demo in the full app (German, P101–P103) | [`../demo_script.md`](../demo_script.md#appendix-appointment-booking--p101p102p103) |
| Design (spec) | [`../superpowers/specs/2026-12-18-terminbuchung-design.md`](../superpowers/specs/2026-12-18-terminbuchung-design.md) |
| Implementation plan | [`../superpowers/plans/2026-12-18-terminbuchung.md`](../superpowers/plans/2026-12-18-terminbuchung.md) |
| Submitting and scheduling the review (Turing College) | [guide](https://doku-v02-production.up.railway.app/p/f3dbf8bc-2dae-4230-938d-3144110ea74a) |

## Two apps, one package

```mermaid
flowchart LR
    P["packages/appointments<br/>domain logic, 7 tools, travel, SQL stores"]
    P --> M["Full app (this repo)<br/>apps/streamlit_ui + orchestrator API<br/>Postgres, Kafka, German"]
    P --> L["Lite app (exam)<br/>apps/appointment_lite<br/>SQLite, Streamlit, DE/EN"]
    L -- "scripts/export_exam.py" --> E["Exam repo<br/>smeder-AE.3.6"]
```

- The **lite app** is what the reviewer sees. It imports nothing from the full app except the
  shared package and `tracing.py`; a test checks that.
- `scripts/export_exam.py --target ../smeder-AE.3.6 --strict` copies exactly the files listed
  in [`../../exam/manifest.yaml`](../../exam/manifest.yaml), only git-tracked files, and never
  touches `135.md`. It does not commit or push.

## Run the lite app locally

```bash
cd /path/to/agentic_health_insurance_app-terminbuchung   # or the exam repo after the export
uv run streamlit run apps/appointment_lite/app.py --server.port=8503
```

Needs `OPENROUTER_API_KEY` in `.env` (without it the app starts but does not answer). The
first start creates `data/app.db`; delete that file to reset the demo data. Use another
file with `DB_PATH=/some/where/app.db`.

## Requirements of 135.md and where they are met

| Requirement | Status | Evidence |
|---|---|---|
| 1. Agent purpose, usefulness, target users | ✅ | exam README §1 |
| 2. Core functionality | ✅ | 7 tools, four confirmations, real travel times, memory (exam README §2) |
| 3. User interface | ✅ | Streamlit: chat, What I remember, My appointments, Help, Developer settings |
| 4. Tools, error handling, real-world use | ✅ | timeouts, "not computable", `slot_taken`, idempotent booking, `stale_value` (exam README §4) |
| 5. Documentation, examples, decisions | ✅ | exam README §5, this folder |

**Optional tasks:** Easy 1–5 ✅ · Medium 1, 2, 3, 6, 7, 8 ✅ · Medium 5 partly (ratings stored,
not learned from) · Medium 4 not claimed (no login) · Hard 2 (LangSmith), Hard 3 (DeepEval),
Hard 5 (external data) ✅ · Hard 1 and 4 omitted on purpose. The bonus needs 2 Medium and
1 Hard, so it is met with room to spare. The full table with files is in the exam README,
section "Optional tasks".

## Checklist before the review

- [ ] Task 15 finished: `docs/evaluation_report.md` and `docs/llm_critique.md` exist, gate
      `confirmation_respected = 1.0`, cost noted.
- [ ] Final review of the branch done, small fixes applied.
- [ ] Export run with `--strict`; tests green in the exam repo
      (`uv sync && uv run pytest -q`).
- [ ] Exam repo: branch `appointment-lite` pushed, PR opened, **merged by you** into `main`.
- [ ] Main repo: PR(s) for `feat/terminbuchung` reviewed and merged by you.
- [ ] Walk through [`demo_exam.md`](demo_exam.md) once in the browser, in the exam repo,
      with a fresh `data/app.db`.
- [ ] Optional: set `LANGSMITH_API_KEY` and `LANGSMITH_TRACING=true` in the exam repo's `.env`
      to show a trace live.
- [ ] Read [`review_prep.md`](review_prep.md) once; the "likely questions" are the core.
- [ ] Schedule the review (guide link above).
