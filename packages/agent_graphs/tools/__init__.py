from agent_graphs.tools.benefits import get_benefit_history_impl
from agent_graphs.tools.knowledge import search_health_info_impl
from tool_contracts import ToolRegistry
from tool_contracts.benefits import BENEFIT_HISTORY_SPEC
from tool_contracts.knowledge import SEARCH_HEALTH_INFO_SPEC


def build_tool_registry() -> ToolRegistry:
    """Registry with every implemented tool."""
    registry = ToolRegistry()
    registry.register(BENEFIT_HISTORY_SPEC, get_benefit_history_impl)
    registry.register(SEARCH_HEALTH_INFO_SPEC, search_health_info_impl)
    return registry
