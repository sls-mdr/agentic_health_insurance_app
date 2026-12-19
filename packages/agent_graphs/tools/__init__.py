from agent_graphs.tools.appointments import APPOINTMENT_IMPLS
from agent_graphs.tools.benefits import get_benefit_history_impl
from agent_graphs.tools.care import find_contact_point_impl, request_callback_impl
from agent_graphs.tools.knowledge import search_health_info_impl
from agent_graphs.tools.master_data import (
    get_insured_profile_impl,
    update_master_data_impl,
    validate_master_data_change_impl,
)
from agent_graphs.tools.notice import (
    calculate_deadline_impl,
    create_objection_draft_impl,
    extract_notice_content_impl,
    search_legal_knowledge_impl,
)
from tool_contracts import ToolRegistry
from tool_contracts.appointments import APPOINTMENT_SPECS
from tool_contracts.benefits import BENEFIT_HISTORY_SPEC
from tool_contracts.care import FIND_CONTACT_POINT_SPEC, REQUEST_CALLBACK_SPEC
from tool_contracts.knowledge import SEARCH_HEALTH_INFO_SPEC
from tool_contracts.legal import CALCULATE_DEADLINE_SPEC, SEARCH_LEGAL_SPEC
from tool_contracts.master_data import (
    GET_INSURED_PROFILE_SPEC,
    UPDATE_MASTER_DATA_SPEC,
    VALIDATE_MASTER_DATA_SPEC,
)
from tool_contracts.notice import CREATE_OBJECTION_SPEC, EXTRACT_NOTICE_SPEC


def build_tool_registry() -> ToolRegistry:
    """Registry with every implemented tool."""
    registry = ToolRegistry()
    registry.register(BENEFIT_HISTORY_SPEC, get_benefit_history_impl)
    registry.register(SEARCH_HEALTH_INFO_SPEC, search_health_info_impl)
    registry.register(FIND_CONTACT_POINT_SPEC, find_contact_point_impl)
    registry.register(REQUEST_CALLBACK_SPEC, request_callback_impl)
    registry.register(EXTRACT_NOTICE_SPEC, extract_notice_content_impl)
    registry.register(CALCULATE_DEADLINE_SPEC, calculate_deadline_impl)
    registry.register(SEARCH_LEGAL_SPEC, search_legal_knowledge_impl)
    registry.register(CREATE_OBJECTION_SPEC, create_objection_draft_impl)
    registry.register(GET_INSURED_PROFILE_SPEC, get_insured_profile_impl)
    registry.register(VALIDATE_MASTER_DATA_SPEC, validate_master_data_change_impl)
    registry.register(UPDATE_MASTER_DATA_SPEC, update_master_data_impl)
    for name, spec in APPOINTMENT_SPECS.items():
        registry.register(spec, APPOINTMENT_IMPLS[name])
    return registry
