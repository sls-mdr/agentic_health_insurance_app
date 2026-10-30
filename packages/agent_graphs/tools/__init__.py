from agent_graphs.tools.benefits import get_benefit_history_impl
from tool_contracts import ToolRegistry
from tool_contracts.benefits import BENEFIT_HISTORY_SPEC


def build_tool_registry() -> ToolRegistry:
    """Registry with every implemented tool."""
    registry = ToolRegistry()
    registry.register(BENEFIT_HISTORY_SPEC, get_benefit_history_impl)
    return registry
