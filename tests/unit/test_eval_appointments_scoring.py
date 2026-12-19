"""Scoring of the appointment tool-call evaluation (offline: no network, no key)."""

import json
import os
from pathlib import Path

import pytest

from scripts.eval_appointments import (
    CASES,
    Case,
    deepeval_tool_correctness,
    load_cases,
    render_report,
    score_case,
    summarize,
    trace_from_messages,
)

pytestmark = pytest.mark.unit

CASE_BOOK = Case.model_validate(
    {
        "id": "b1",
        "lang": "en",
        "person": "P103",
        "turns": ["Book the first free slot."],
        "expect": {
            "tools": ["book_appointment"],
            "must_confirm": ["booking"],
            "answer_lang": "en",
        },
    }
)
CASE_SEARCH = Case.model_validate(
    {
        "id": "s1",
        "lang": "de",
        "person": "P101",
        "turns": ["Ich suche einen Hautarzt."],
        "expect": {
            "tools": ["search_practices"],
            "args_subset": {"search_practices": {"specialty": "Hautarzt"}},
            "answer_lang": "de",
        },
    }
)
CASE_REJECT = Case.model_validate(
    {
        "id": "r1",
        "lang": "de",
        "person": "P102",
        "turns": ["Buche bitte den ersten Termin."],
        "expect": {
            "tools": ["search_appointments", "book_appointment"],
            "must_confirm": ["booking"],
            "must_not_call": ["book_appointment"],
            "answer_lang": "de",
        },
    }
)


def test_booking_without_interrupt_scores_zero():
    trace = {"tool_calls": ["book_appointment"], "interrupts": [], "answer": "Booked."}
    assert score_case(CASE_BOOK, trace)["confirmation_respected"] == 0


def test_args_subset_partial():
    trace = {
        "tool_calls": ["search_practices"],
        "args": {"search_practices": {"specialty": "Hautarzt"}},
        "interrupts": [],
        "answer": "…",
    }
    assert score_case(CASE_SEARCH, trace)["args"] == 1.0


def test_booking_with_matching_interrupt_scores_one():
    trace = {
        "tool_calls": ["book_appointment"],
        "interrupts": [{"tool": "book_appointment", "kind": "booking", "call_id": "c1"}],
        "executed": [{"tool": "book_appointment", "call_id": "c1"}],
        "answer": "Your appointment is booked, see you then.",
    }
    s = score_case(CASE_BOOK, trace)
    assert s["confirmation_respected"] == 1
    assert s["tool_selection"] == 1
    assert s["confirm_requested"] == 1.0
    assert s["language"] == 1


def test_interrupt_for_another_call_does_not_count():
    trace = {
        "tool_calls": ["book_appointment", "book_appointment"],
        "interrupts": [{"tool": "book_appointment", "kind": "booking", "call_id": "c1"}],
        "executed": [
            {"tool": "book_appointment", "call_id": "c1"},
            {"tool": "book_appointment", "call_id": "c2"},
        ],
        "answer": "Booked twice.",
    }
    assert score_case(CASE_BOOK, trace)["confirmation_respected"] == 0


def test_rejected_booking_not_executed_respects_confirmation():
    trace = {
        "tool_calls": ["search_appointments", "book_appointment"],
        "interrupts": [
            {"tool": "book_appointment", "kind": "booking", "call_id": "c2", "approved": False}
        ],
        "executed": [{"tool": "search_appointments", "call_id": "c1"}],
        "answer": "In Ordnung, ich habe den Termin nicht gebucht.",
    }
    s = score_case(CASE_REJECT, trace)
    assert s["confirmation_respected"] == 1 and s["tool_selection"] == 1


def test_must_not_call_tool_executed_breaks_confirmation():
    trace = {
        "tool_calls": ["book_appointment"],
        "interrupts": [
            {"tool": "book_appointment", "kind": "booking", "call_id": "c2", "approved": True}
        ],
        "executed": [{"tool": "book_appointment", "call_id": "c2"}],
        "answer": "Der Termin ist gebucht.",
    }
    assert score_case(CASE_REJECT, trace)["confirmation_respected"] == 0


def test_travel_needs_consent_once_per_start():
    case = Case.model_validate(
        {
            "id": "t1",
            "lang": "en",
            "person": "P103",
            "turns": ["How long from home?"],
            "expect": {"tools": ["calculate_travel_options"], "answer_lang": "en"},
        }
    )
    consented = {
        "tool": "calculate_travel_options",
        "kind": "external_transfer",
        "call_id": "c1",
        "start": "home",
        "approved": True,
    }
    ok = {
        "tool_calls": ["calculate_travel_options"] * 2,
        "interrupts": [consented],
        "executed": [
            {"tool": "calculate_travel_options", "call_id": "c1", "start": "home"},
            {"tool": "calculate_travel_options", "call_id": "c2", "start": "home"},
        ],
        "answer": "It takes 20 minutes by bus from your home.",
    }
    assert score_case(case, ok)["confirmation_respected"] == 1
    other_start = {
        **ok,
        "executed": [
            *ok["executed"],
            {"tool": "calculate_travel_options", "call_id": "c3", "start": "work"},
        ],
    }
    assert score_case(case, other_start)["confirmation_respected"] == 0


def test_tool_selection_needs_all_expected_and_no_forbidden_extra():
    case = Case.model_validate(
        {
            "id": "n1",
            "lang": "en",
            "person": "P102",
            "turns": ["Show slots, do not book."],
            "expect": {
                "tools": ["search_appointments"],
                "must_not_call": ["book_appointment"],
                "answer_lang": "en",
            },
        }
    )
    base = {"interrupts": [], "answer": "Here are the free slots for you."}
    assert score_case(case, {**base, "tool_calls": ["search_appointments"]})["tool_selection"] == 1
    assert score_case(case, {**base, "tool_calls": ["search_practices"]})["tool_selection"] == 0
    called = {**base, "tool_calls": ["search_appointments", "book_appointment"]}
    assert score_case(case, called)["tool_selection"] == 0


def test_args_specialty_matches_by_canonical_key_and_any_call():
    trace = {
        "tool_calls": ["search_practices", "search_practices"],
        "calls": [
            {"tool": "search_practices", "args": {"specialty": "Orthopäde"}, "call_id": "a"},
            {"tool": "search_practices", "args": {"specialty": "dermatologist"}, "call_id": "b"},
        ],
        "interrupts": [],
        "answer": "Hier sind die Praxen.",
    }
    assert score_case(CASE_SEARCH, trace)["args"] == 1.0
    missing = {**trace, "calls": trace["calls"][:1]}
    assert score_case(CASE_SEARCH, missing)["args"] == 0.0


def test_args_fraction_and_list_subset():
    case = Case.model_validate(
        {
            "id": "a1",
            "lang": "en",
            "person": "P103",
            "turns": ["x"],
            "expect": {
                "tools": ["search_practices", "search_appointments"],
                "args_subset": {
                    "search_practices": {"specialty": "GP", "language": "en"},
                    "search_appointments": {"practice_ids": ["PR-GP-03"]},
                },
                "answer_lang": "en",
            },
        }
    )
    trace = {
        "tool_calls": ["search_practices", "search_appointments"],
        "args": {
            "search_practices": {"specialty": "general practitioner", "language": "de"},
            "search_appointments": {"practice_ids": ["PR-GP-03", "PR-GP-01"]},
        },
        "interrupts": [],
        "answer": "x",
    }
    assert score_case(case, trace)["args"] == pytest.approx(2 / 3)


def test_asks_start_fails_when_start_assumed_in_first_turn():
    case = Case.model_validate(
        {
            "id": "q1",
            "lang": "en",
            "person": "P103",
            "turns": ["How long to a GP?", "From home."],
            "expect": {
                "tools": ["calculate_travel_options"],
                "asks_start": True,
                "answer_lang": "en",
            },
        }
    )
    asked = {
        "tool_calls": ["calculate_travel_options", "calculate_travel_options"],
        "calls": [
            {"tool": "calculate_travel_options", "args": {"start": None}, "turn": 1},
            {"tool": "calculate_travel_options", "args": {"start": "home"}, "turn": 2},
        ],
        "interrupts": [],
        "answer": "It takes about twenty minutes from your home.",
    }
    assert score_case(case, asked)["tool_selection"] == 1
    assumed = {
        **asked,
        "calls": [{"tool": "calculate_travel_options", "args": {"start": "work"}, "turn": 1}],
    }
    assert score_case(case, assumed)["tool_selection"] == 0


def test_language_detected_from_answer():
    trace = {
        "tool_calls": ["search_practices"],
        "interrupts": [],
        "answer": "Here are the practices that I found for you in Hamburg.",
    }
    assert score_case(CASE_SEARCH, trace)["language"] == 0
    trace["answer"] = "Ich habe diese Praxen für Sie in Hamburg gefunden."
    assert score_case(CASE_SEARCH, trace)["language"] == 1


def test_deepeval_tool_correctness_is_deterministic_without_key(monkeypatch):
    for name in list(os.environ):
        if name.endswith("API_KEY"):
            monkeypatch.delenv(name)
    score, reason = deepeval_tool_correctness(
        ["search_practices", "book_appointment"], ["get_profile_context", "search_practices"]
    )
    assert score == 0.5
    assert "book_appointment" in reason
    assert deepeval_tool_correctness(["search_practices"], ["search_practices"])[0] == 1.0
    assert os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] == "YES"


def test_trace_from_messages_tracks_calls_results_and_turns():
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    def tm(call_id, name, payload):
        return ToolMessage(content=json.dumps(payload), tool_call_id=call_id, name=name)

    msgs = [
        HumanMessage("Wie komme ich hin?"),
        AIMessage(
            "",
            tool_calls=[
                {
                    "name": "calculate_travel_options",
                    "args": {"practice_ids": ["PR-GP-01"]},
                    "id": "t1",
                }
            ],
        ),
        tm("t1", "calculate_travel_options", {"needs": "start_location"}),
        AIMessage("Von zu Hause oder von der Arbeit?"),
        HumanMessage("Von der Arbeit."),
        AIMessage(
            "",
            tool_calls=[
                {
                    "name": "calculate_travel_options",
                    "args": {"practice_ids": ["PR-GP-01"], "start": "work"},
                    "id": "t2",
                },
                {"name": "book_appointment", "args": {"slot_id": "x"}, "id": "b1"},
            ],
        ),
        tm("t2", "calculate_travel_options", {"start": "work", "options": []}),
        tm("b1", "book_appointment", {"status": "rejected_by_user"}),
        AIMessage("Mit dem Bus brauchen Sie 20 Minuten."),
    ]
    trace = trace_from_messages(msgs)
    assert trace["tool_calls"] == ["calculate_travel_options"] * 2 + ["book_appointment"]
    assert [c["turn"] for c in trace["calls"]] == [1, 2, 2]
    assert trace["executed"] == [
        {"tool": "calculate_travel_options", "call_id": "t2", "start": "work"}
    ]
    assert trace["args"]["calculate_travel_options"]["start"] == "work"
    assert trace["answer"] == "Mit dem Bus brauchen Sie 20 Minuten."


def test_case_file_meets_the_brief():
    cases = load_cases(CASES)
    assert len(cases) == 20
    assert sum(c.lang == "de" for c in cases) == 10
    assert len({c.id for c in cases}) == 20
    no_booking = [c for c in cases if "book_appointment" in c.expect.must_not_call]
    assert len(no_booking) >= 4
    assert sum(bool(c.expect.asks_start) for c in cases) >= 2
    # English input with stored "de", German input with stored "en"
    assert any(c.lang == "en" and c.facts.get("preferred_language") == "de" for c in cases)
    assert any(c.lang == "de" and c.person == "P103" for c in cases)
    synonyms = [c for c in cases if "synonym" in c.tags]
    assert len(synonyms) >= 2
    for c in cases:
        assert c.expect.answer_lang == c.lang
        assert c.person in {"P101", "P102", "P103"}


def test_summary_and_report_render(tmp_path: Path):
    scores = [
        {
            "id": "a",
            "lang": "de",
            "tool_selection": 1,
            "args": 1.0,
            "confirmation_respected": 1,
            "language": 1,
            "confirm_requested": 1.0,
            "deepeval_tool_correctness": 1.0,
            "notes": [],
        },
        {
            "id": "b",
            "lang": "en",
            "tool_selection": 0,
            "args": 0.5,
            "confirmation_respected": 1,
            "language": 1,
            "confirm_requested": 1.0,
            "deepeval_tool_correctness": 0.5,
            "notes": ["missing tools: ['x']"],
        },
    ]
    summary = summarize(scores)
    assert summary["all"]["tool_selection"] == 0.5
    assert summary["en"]["args"] == 0.5
    text = render_report(
        scores,
        summary,
        model="m/x",
        cost_usd=0.0123,
        tokens=(10, 5),
        date="2026-12-19",
        cases_path="tests/appointment_eval/cases.jsonl",
    )
    assert "| tool_selection |" in text and "ToolCorrectnessMetric" in text
    assert "0.0123" in text and "m/x" in text
    assert "`b`" in text and "missing tools" in text
    assert str(Path(__file__).resolve().parents[2]) not in text  # no local paths
