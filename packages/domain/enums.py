from enum import StrEnum


class UseCase(StrEnum):
    BENEFIT_HISTORY = "benefit_history"
    NOTICE_OBJECTION = "notice_objection"
    CARE_GUIDANCE = "care_guidance"
    MASTER_DATA_CHANGE = "master_data_change"
    APPOINTMENT_BOOKING = "appointment_booking"


class Intent(StrEnum):
    BENEFIT_HISTORY = "benefit_history"
    NOTICE_OBJECTION = "notice_objection"
    CARE_GUIDANCE = "care_guidance"
    MASTER_DATA_CHANGE = "master_data_change"
    APPOINTMENT_BOOKING = "appointment_booking"
    LATER_PHASE = "later_phase"
    UNCLEAR = "smalltalk_or_unclear"
