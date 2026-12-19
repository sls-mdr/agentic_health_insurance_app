"""The lite shell and its tests are exported alone: only allowed imports."""

import ast
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
TREES = [ROOT / "apps" / "appointment_lite", ROOT / "tests" / "appointment_lite"]
FIRST_PARTY = {
    "app_settings",
    "domain",
    "event_contracts",
    "model_gateway",
    "tool_contracts",
    "data_access",
    "security",
    "rag",
    "agent_graphs",
    "observability",
    "orchestrator_api",
    "streamlit_ui",
    "service_worker",
    "service_cockpit",
    "outbox_worker",
    "appointments",
    "appointment_lite",
    "packages",
    "apps",
    "tests",
    "infra",
    "scripts",
}
ALLOWED_FIRST_PARTY = {"appointments", "appointment_lite", "observability.tracing"}


def _allowed(name: str) -> bool:
    top = name.split(".")[0]
    if top in sys.stdlib_module_names:
        return True
    if top not in FIRST_PARTY:
        return True  # third-party library
    return any(name == a or name.startswith(a + ".") for a in ALLOWED_FIRST_PARTY)


def test_lite_imports_only_allowed_modules():
    files = [p for tree in TREES for p in tree.rglob("*.py")]
    assert files
    for path in files:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
                if node.module == "observability":
                    names = [f"observability.{a.name}" for a in node.names]
            else:
                continue
            for name in names:
                assert _allowed(name), f"{path}: {name}"


def test_tracing_module_is_settings_free():
    tree = ast.parse((ROOT / "packages" / "observability" / "tracing.py").read_text())
    for node in tree.body:  # module level only; TYPE_CHECKING imports are not executed
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in FIRST_PARTY - {"observability"}
        if isinstance(node, ast.Import):
            for a in node.names:
                assert a.name.split(".")[0] not in FIRST_PARTY - {"observability"}
