import ast
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ALLOWED = {"pydantic", "sqlalchemy", "httpx", "appointments"}
PACKAGE = Path(__file__).resolve().parents[3] / "packages" / "appointments"


def test_package_imports_only_allowed_modules():
    files = list(PACKAGE.rglob("*.py"))
    assert files
    for path in files:
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            for name in names:
                top = name.split(".")[0]
                assert top in ALLOWED or top in sys.stdlib_module_names, f"{path}: {name}"
