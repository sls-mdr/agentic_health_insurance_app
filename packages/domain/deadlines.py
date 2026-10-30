"""Deterministic objection deadline (design 6.2). No model involved.

Bekanntgabe: received date, else 4th day after dispatch (§ 37 Abs. 2 SGB X).
Period: one month (§ 84 Abs. 1 SGG); one year without a Rechtsbehelfsbelehrung
(§ 66 Abs. 2 SGG); no end date for an unclear one. Weekend/holiday shift (§ 64 Abs. 3 SGG)
with federal holidays only (documented simplification).
"""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Literal

import holidays
from dateutil.relativedelta import relativedelta
from pydantic import BaseModel

WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


class DeadlineInput(BaseModel):
    dispatch_date: date | None
    received_date: date | None
    legal_remedy_status: Literal["present", "missing", "unclear"]


class DeadlineStep(BaseModel):
    label: str
    value: str


class DeadlineResult(BaseModel):
    status: Literal["calculated", "not_determinable"]
    deadline: date | None
    rule: str | None
    steps: list[DeadlineStep]
    reason: Literal["legal_remedy_unclear", "no_start_date"] | None


def is_federal_holiday(d: date) -> bool:
    return d in holidays.Germany(years=d.year)


def _fmt(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]}, {d.strftime('%d.%m.%Y')}"


def calculate_deadline(inp: DeadlineInput, *,
                       is_holiday: Callable[[date], bool] = is_federal_holiday
                       ) -> DeadlineResult:
    steps: list[DeadlineStep] = []
    if inp.legal_remedy_status == "unclear":
        steps.append(DeadlineStep(label="Rechtsbehelfsbelehrung",
                                  value="unklar – ein Fristende kann nicht sicher berechnet "
                                        "werden"))
        return DeadlineResult(status="not_determinable", deadline=None, rule=None, steps=steps,
                              reason="legal_remedy_unclear")
    if inp.received_date is not None:
        start = inp.received_date
        steps.append(DeadlineStep(label="Zugang laut Ihrer Angabe", value=_fmt(start)))
    elif inp.dispatch_date is not None:
        steps.append(DeadlineStep(label="Aufgabe zur Post", value=_fmt(inp.dispatch_date)))
        start = inp.dispatch_date + timedelta(days=4)
        steps.append(DeadlineStep(
            label="Bekanntgabe am vierten Tag nach Aufgabe zur Post (§ 37 Abs. 2 SGB X)",
            value=_fmt(start)))
    else:
        return DeadlineResult(status="not_determinable", deadline=None, rule=None, steps=steps,
                              reason="no_start_date")

    if inp.legal_remedy_status == "present":
        end, rule, period = start + relativedelta(months=1), "§ 84 Abs. 1 SGG", "ein Monat"
    else:
        end, rule, period = start + relativedelta(years=1), "§ 66 Abs. 2 SGG", "ein Jahr"
    steps.append(DeadlineStep(label=f"Frist: {period} ({rule})", value=_fmt(end)))
    while end.weekday() >= 5 or is_holiday(end):
        kind = ("einen Samstag" if end.weekday() == 5 else "einen Sonntag"
                if end.weekday() == 6 else "einen Feiertag")
        steps.append(DeadlineStep(
            label="Verschiebung",
            value=f"{_fmt(end)} fällt auf {kind} – Fristende verschiebt sich (§ 64 Abs. 3 SGG)"))
        end += timedelta(days=1)
    steps.append(DeadlineStep(label="Fristende", value=_fmt(end)))
    return DeadlineResult(status="calculated", deadline=end, rule=rule, steps=steps, reason=None)
