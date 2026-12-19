"""Per-use-case model policy (Spec 2.4, 4.5). The only place that decides model roles."""

from pydantic import BaseModel

from appointments.tools import TOOL_BY_NAME
from domain import UseCase
from model_gateway.roles import ModelRole

P, CS, CR = ModelRole.PRIVATE_DATA, ModelRole.CLOUD_STANDARD, ModelRole.CLOUD_REASONING


class PolicyViolation(Exception):
    pass


class UseCasePolicy(BaseModel):
    use_case: UseCase
    roles: dict[str, ModelRole]
    allowed_tools: frozenset[str]
    cloud_fields: frozenset[str]
    confirmation_tools: frozenset[str]
    max_runtime_s: int


POLICIES: dict[UseCase, UseCasePolicy] = {
    UseCase.BENEFIT_HISTORY: UseCasePolicy(
        use_case=UseCase.BENEFIT_HISTORY,
        roles={"answer": P, "extract": P},
        allowed_tools=frozenset({"get_benefit_history"}),
        cloud_fields=frozenset(), confirmation_tools=frozenset(), max_runtime_s=60,
    ),
    UseCase.NOTICE_OBJECTION: UseCasePolicy(
        use_case=UseCase.NOTICE_OBJECTION,
        roles={k: P for k in ("answer", "extract", "reasons", "rag_contextualize",
                              "rag_translate", "rag_grade", "rag_answer")},
        allowed_tools=frozenset({"extract_notice_content", "search_legal_knowledge",
                                 "calculate_deadline", "create_objection_draft"}),
        cloud_fields=frozenset(),
        confirmation_tools=frozenset({"create_objection_draft"}), max_runtime_s=120,
    ),
    UseCase.CARE_GUIDANCE: UseCasePolicy(
        use_case=UseCase.CARE_GUIDANCE,
        roles={"care_collect": CS, "rag_contextualize": CS, "rag_translate": CS,
               "rag_grade": CS, "rag_answer": CR, "answer": P},
        allowed_tools=frozenset({"search_verified_health_information", "find_contact_point",
                                 "request_callback", "save_profile_fact"}),
        cloud_fields=frozenset({"care_role", "relation", "support_need", "living_situation",
                                "existing_benefits", "acute_burden", "desired_counseling",
                                "has_care_level", "region"}),
        confirmation_tools=frozenset({"request_callback", "save_profile_fact"}),
        max_runtime_s=120,
    ),
    UseCase.MASTER_DATA_CHANGE: UseCasePolicy(
        use_case=UseCase.MASTER_DATA_CHANGE,
        roles={"answer": P, "extract": P},
        allowed_tools=frozenset({"get_insured_profile", "validate_master_data_change",
                                 "update_master_data"}),
        cloud_fields=frozenset(),
        confirmation_tools=frozenset({"update_master_data"}), max_runtime_s=60,
    ),
    UseCase.APPOINTMENT_BOOKING: UseCasePolicy(
        use_case=UseCase.APPOINTMENT_BOOKING,
        roles={"answer": P, "extract": P},
        allowed_tools=frozenset(TOOL_BY_NAME),
        cloud_fields=frozenset(),
        # external_transfer is gated here (not via has_side_effect): no routing call
        # leaves the system before the person agreed
        confirmation_tools=frozenset({"calculate_travel_options", "book_appointment",
                                      "cancel_appointment", "save_profile_fact"}),
        max_runtime_s=120,
    ),
}

ORCHESTRATION_ROLES: dict[str, ModelRole] = {"route": P, "safety": P}


def role_for(use_case: UseCase | None, purpose: str) -> ModelRole:
    roles = ORCHESTRATION_ROLES if use_case is None else POLICIES[use_case].roles
    if purpose not in roles:
        raise PolicyViolation(f"purpose {purpose!r} not allowed for {use_case}")
    return roles[purpose]


def assert_tool_allowed(use_case: UseCase, tool_name: str) -> None:
    if tool_name not in POLICIES[use_case].allowed_tools:
        raise PolicyViolation(f"tool {tool_name!r} not allowed for {use_case}")
