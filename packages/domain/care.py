"""Care guidance domain: slots to clarify and rule-based next steps (Story 6)."""

from typing import Literal

from pydantic import BaseModel


class CareSlots(BaseModel):
    care_role: Literal["self", "relative", "other"] | None = None
    relation: str | None = None
    support_need: str | None = None
    living_situation: str | None = None
    existing_benefits: str | None = None
    has_care_level: bool | None = None
    acute_burden: Literal["low", "medium", "high"] | None = None
    desired_counseling: str | None = None


REQUIRED_SLOTS = ("care_role", "support_need")
MAX_QUESTIONS = 3


def next_missing_slot(slots: CareSlots, asked: list[str]) -> str | None:
    """Next slot to ask about, or None when the flow can answer.

    Order: care_role, support_need, has_care_level, living_situation (relatives only).
    A slot is asked at most once; at most three questions per flow.
    """
    if len(asked) >= MAX_QUESTIONS:
        return None
    candidates = ["care_role", "support_need", "has_care_level"]
    if slots.care_role == "relative":
        candidates.append("living_situation")
    for slot in candidates:
        if getattr(slots, slot) is None and slot not in asked:
            return slot
    return None


def merge_slots(old: CareSlots, new: CareSlots) -> CareSlots:
    """New non-null values win."""
    return old.model_copy(update={k: v for k, v in new.model_dump().items() if v is not None})


class NextStep(BaseModel):
    key: str
    title: str
    detail: str
    legal_ref: str | None


_HOME = ("zu hause", "daheim", "wohnung", "zuhause")


def _step(key: str, legal_ref: str | None) -> NextStep:
    from domain.texts import t

    return NextStep(key=key, title=t(f"care.step.{key}.title"),
                    detail=t(f"care.step.{key}.detail"), legal_ref=legal_ref)


def derive_next_steps(slots: CareSlots) -> list[NextStep]:
    """Deterministic next steps; the order of the rules is the order of the result."""
    steps = [_step("pflegeberatung", "§ 7a SGB XI")]
    if slots.has_care_level is not True:
        steps.append(_step("pflegegrad_beantragen", "§§ 14, 15, 18 SGB XI"))
    if slots.care_role == "relative":
        steps.append(_step("rolle_klaeren", None))
    if slots.acute_burden == "high":
        steps.append(_step("entlastung", "§§ 39, 42 SGB XI"))
    living = (slots.living_situation or "").lower()
    if slots.has_care_level is True and any(w in living for w in _HOME):
        steps.append(_step("entlastungsbetrag", "§ 45b SGB XI"))
    return steps
