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
