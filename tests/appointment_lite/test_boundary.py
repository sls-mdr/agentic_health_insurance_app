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


def _relative_target(path: Path, level: int, module: str | None) -> Path:
    """Directory or module path a relative import points to."""
    base = path.parent
    for _ in range(level - 1):
        base = base.parent
    return base.joinpath(*module.split(".")) if module else base


def violations(source: str, path: Path, tree_root: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names if not _allowed(a.name)]
        elif isinstance(node, ast.ImportFrom):
            if node.level > 0:
                # relative imports must stay inside the exported tree
                target = _relative_target(path, node.level, node.module)
                if not target.resolve().is_relative_to(tree_root.resolve()):
                    found.append("." * node.level + (node.module or ""))
                continue
            names = [node.module or ""]
            if node.module == "observability":
                names = [f"observability.{a.name}" for a in node.names]
            found += [n for n in names if not _allowed(n)]
    return found


def test_lite_imports_only_allowed_modules():
    files = [(p, tree) for tree in TREES for p in tree.rglob("*.py")]
    assert files
    for path, tree in files:
        assert violations(path.read_text(), path, tree) == [], path


def test_boundary_check_catches_forbidden_imports():
    tree = TREES[1]
    here = tree / "x.py"
    assert violations("from .fake_chat import FakeChat", here, tree) == []
    assert violations("from observability import tracing", here, tree) == []
    assert violations("from ..unit import conftest", here, tree) == ["..unit"]
    assert violations("from .. import fakes", here, tree) == [".."]
    assert violations("from app_settings import Settings", here, tree) == ["app_settings"]
    assert violations("import agent_graphs.tools", here, tree) == ["agent_graphs.tools"]
    assert violations("from observability import logging", here, tree) == ["observability.logging"]
    assert violations("from tests.fakes import FakeChatModel", here, tree) == ["tests.fakes"]


def test_tracing_module_is_settings_free():
    tree = ast.parse((ROOT / "packages" / "observability" / "tracing.py").read_text())
    for node in tree.body:  # module level only; TYPE_CHECKING imports are not executed
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in FIRST_PARTY - {"observability"}
        if isinstance(node, ast.Import):
            for a in node.names:
                assert a.name.split(".")[0] not in FIRST_PARTY - {"observability"}
