from enum import StrEnum


class UseCase(StrEnum):
    BENEFIT_HISTORY = "benefit_history"
    NOTICE_OBJECTION = "notice_objection"
    CARE_GUIDANCE = "care_guidance"


class Intent(StrEnum):
    BENEFIT_HISTORY = "benefit_history"
    NOTICE_OBJECTION = "notice_objection"
    CARE_GUIDANCE = "care_guidance"
    LATER_PHASE = "later_phase"
    UNCLEAR = "smalltalk_or_unclear"
