"""Export of the standalone exam repo (scripts/export_exam.py, exam/ templates)."""

import ast
import json
import re
import subprocess
import sys
import warnings
from pathlib import Path

import pytest
import yaml

from scripts.export_exam import ExportError, export, load_manifest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = {
    "agent_graphs",
    "data_access",
    "event_contracts",
    "model_gateway",
    "domain",
    "app_settings",
    "tool_contracts",
    "security",
    "rag",
    "orchestrator_api",
    "streamlit_ui",
    "service_worker",
    "service_cockpit",
    "outbox_worker",
}


def git_init(path: Path) -> Path:
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    return path


def fake_source(root: Path, manifest: dict, files: dict[str, str]) -> Path:
    """A tiny source tree with its own manifest (for the delete/missing-source rules)."""
    (root / "exam").mkdir(parents=True)
    (root / "exam" / "manifest.yaml").write_text(yaml.safe_dump(manifest))
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "init"], check=True)
    return root


@pytest.fixture(scope="module")
def exported(tmp_path_factory) -> Path:
    target = git_init(tmp_path_factory.mktemp("exp") / "exam")
    (target / "135.md").write_text("task")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # Task 15 outputs may not exist yet
        export(target, source_root=ROOT)
    return target


def test_export_keeps_task_file_and_writes_manifest(exported):
    assert (exported / "135.md").read_text() == "task"
    assert (exported / ".git").is_dir()
    assert (exported / "packages/appointments/service.py").exists()
    assert (exported / "packages/observability/tracing.py").exists()
    assert (exported / "packages/observability/__init__.py").exists()
    assert not (exported / "packages/observability/logging.py").exists()
    assert (exported / "apps/appointment_lite/app.py").exists()
    assert (exported / "tests/appointment_lite/fake_chat.py").exists()
    assert (exported / "tests/fixtures/travel/osrm_car.json").exists()
    for name in ("README.md", "pyproject.toml", ".env.example", "Makefile", ".gitignore"):
        assert (exported / name).exists(), name
    assert not (exported / "manifest.yaml").exists()
    assert not (exported / "tests/fakes.py").exists()  # R2
    assert not (exported / "tests/conftest.py").exists()
    assert not (exported / "tests/unit/conftest.py").exists()
    assert not list(exported.rglob("__pycache__"))
    stamp = (exported / "EXPORTED_FROM").read_text()
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    assert head in stamp
    listed = json.loads((exported / ".export_manifest.json").read_text())["files"]
    assert "packages/appointments/service.py" in listed
    assert "135.md" not in listed and not any(p.startswith(".git/") for p in listed)


def test_manifest_lists_task15_outputs_as_required():
    entries = {e["from"]: e for e in load_manifest(ROOT)["copy"]}
    for src in (
        "tests/appointment_eval/**",
        "scripts/eval_appointments.py",
        "scripts/llm_critique.py",
        "docs/evaluation_report.md",
        "docs/llm_critique.md",
    ):
        assert entries[src].get("required", True) is True, src
    assert "tests/fakes.py" not in entries
    assert entries["packages/appointments/**"].get("required", True) is True


def test_export_removes_files_of_previous_export(tmp_path):
    manifest = {"copy": [{"from": "pkg/**", "to": "pkg"}]}
    src = fake_source(tmp_path / "src", manifest, {"pkg/a.py": "a", "pkg/sub/b.py": "b"})
    target = git_init(tmp_path / "exam")
    (target / "135.md").write_text("task")
    (target / "notes.txt").write_text("mine")
    export(target, source_root=src)
    assert (target / "pkg/sub/b.py").exists()

    (src / "pkg/sub/b.py").unlink()
    (src / "pkg/sub").rmdir()
    written = export(target, source_root=src)
    assert not (target / "pkg/sub").exists()  # removed file and its empty dir
    assert (target / "pkg/a.py").read_text() == "a"
    assert (target / "notes.txt").read_text() == "mine"  # not ours: untouched
    assert (target / "135.md").read_text() == "task"
    assert target / "pkg/a.py" in written


def test_previous_manifest_never_deletes_task_file_or_git(tmp_path):
    src = fake_source(tmp_path / "src", {"copy": [{"from": "a.py", "to": "."}]}, {"a.py": "a"})
    target = git_init(tmp_path / "exam")
    (target / "135.md").write_text("task")
    (target / ".export_manifest.json").write_text(
        json.dumps({"files": ["135.md", ".git/HEAD", "../outside.txt"]})
    )
    (tmp_path / "outside.txt").write_text("x")
    export(target, source_root=src)
    assert (target / "135.md").read_text() == "task"
    assert (target / ".git/HEAD").exists()
    assert (tmp_path / "outside.txt").exists()


def test_manifest_must_not_write_task_file(tmp_path):
    src = fake_source(tmp_path / "src", {"copy": [{"from": "135.md", "to": "."}]}, {"135.md": "x"})
    target = git_init(tmp_path / "exam")
    with pytest.raises(ExportError):
        export(target, source_root=src)


def test_missing_sources_optional_warns_required_fails(tmp_path):
    manifest = {
        "copy": [
            {"from": "a.py", "to": "."},
            {"from": "later/**", "to": "later", "required": False},
        ]
    }
    src = fake_source(tmp_path / "src", manifest, {"a.py": "a"})
    target = git_init(tmp_path / "exam")
    with pytest.warns(UserWarning, match="later/"):
        export(target, source_root=src)
    assert (target / "a.py").exists()

    with pytest.raises(ExportError, match="later/"):
        export(target, source_root=src, strict=True)

    (src / "a.py").unlink()
    with pytest.raises(ExportError, match="a.py"):
        export(target, source_root=src)


def test_refuses_non_git_target(tmp_path):
    target = tmp_path / "plain"
    target.mkdir()
    with pytest.raises(ExportError, match="git"):
        export(target, source_root=ROOT)
    assert list(target.iterdir()) == []


def _type_checking_block(node: ast.AST) -> bool:
    return isinstance(node, ast.If) and "TYPE_CHECKING" in ast.unparse(node.test)


def _runtime_imports(tree: ast.AST):
    """Imports that run at import time (``if TYPE_CHECKING:`` blocks are skipped)."""
    stack = [tree]
    while stack:
        node = stack.pop()
        if _type_checking_block(node):
            stack.extend(node.orelse)
            continue
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module == "observability":
                yield from (f"observability.{a.name}" for a in node.names)
            else:
                yield node.module
        stack.extend(ast.iter_child_nodes(node))


def test_exported_tree_has_no_main_repo_imports(exported):
    files = [p for p in exported.rglob("*.py") if ".git" not in p.parts]
    assert len(files) > 30
    for path in files:
        for name in _runtime_imports(ast.parse(path.read_text())):
            top = name.split(".")[0]
            assert top not in FORBIDDEN, f"{path}: {name}"
            assert not name.startswith(("tests.fakes", "tests.support", "packages.", "apps.")), (
                f"{path}: {name}"
            )
            if top == "observability":
                assert name in ("observability", "observability.tracing"), f"{path}: {name}"


def test_untracked_and_ignored_files_are_never_copied(tmp_path):
    src = fake_source(
        tmp_path / "src", {"copy": [{"from": "pkg/**", "to": "pkg"}]}, {"pkg/a.py": "a"}
    )
    (src / ".gitignore").write_text("*.db\n")
    (src / "pkg/.env").write_text("OPENROUTER_API_KEY=secret")
    (src / "pkg/x.db").write_text("db")
    (src / "pkg/new.py").write_text("untracked")
    target = git_init(tmp_path / "exam")
    export(target, source_root=src)
    assert (target / "pkg/a.py").exists()
    for name in (".env", "x.db", "new.py"):
        assert not (target / "pkg" / name).exists(), name


def test_strict_refuses_dirty_source_unless_allowed(tmp_path):
    src = fake_source(tmp_path / "src", {"copy": [{"from": "a.py", "to": "."}]}, {"a.py": "a"})
    target = git_init(tmp_path / "exam")
    export(target, source_root=src, strict=True)  # clean: fine
    (src / "a.py").write_text("changed")
    with pytest.raises(ExportError, match="uncommitted"):
        export(target, source_root=src, strict=True)
    export(target, source_root=src, strict=True, allow_dirty=True)
    assert "uncommitted" in (target / "EXPORTED_FROM").read_text()
    export(target, source_root=src)  # not strict: dirty is only flagged


def test_refuses_destination_symlink_leaving_target(tmp_path):
    src = fake_source(
        tmp_path / "src", {"copy": [{"from": "pkg/**", "to": "pkg"}]}, {"pkg/a.py": "a"}
    )
    target = git_init(tmp_path / "exam")
    outside = tmp_path / "outside"
    outside.mkdir()
    (target / "pkg").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ExportError, match="leaves the target"):
        export(target, source_root=src)
    assert list(outside.iterdir()) == []


LEAKS = [
    re.compile(r"sls-mdr"),
    re.compile(r"/home/"),
    re.compile(r"[\w.+-]+@(?:gmail|googlemail|web|gmx|outlook|icloud)\.\w+"),
    re.compile(r"sk-or-[\w-]{8,}"),
    re.compile(r"lsv2_[\w-]{8,}"),
    re.compile(r"^\s*LANGSMITH_PROJECT\s*=", re.MULTILINE),  # set in an env-style file
    re.compile(r"agentic_health_insurance_app|\.superpowers"),
]


def test_no_private_data_in_any_exported_file(exported):
    files = [
        p
        for p in exported.rglob("*")
        if p.is_file() and ".git" not in p.relative_to(exported).parts and p.name != "uv.lock"
    ]
    assert len(files) > 50
    for path in files:
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for pattern in LEAKS:
            match = pattern.search(text)
            assert match is None, f"{path.relative_to(exported)}: {match.group(0)}"


def test_exam_templates_are_clean(exported):
    env = (exported / ".env.example").read_text()
    assert "LANGSMITH_PROJECT" not in env
    assert "LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com" in env
    for line in env.splitlines():
        if line.startswith("OPENROUTER_API_KEY=") or line.startswith("LANGSMITH_API_KEY="):
            assert line.split("=", 1)[1] == "", line
    texts = "\n".join(
        (exported / n).read_text()
        for n in ("README.md", "pyproject.toml", "Makefile", ".env.example")
    )
    for leak in ("sls-mdr", "/home/", "agentic_health_insurance_app", ".superpowers"):
        assert leak not in texts, leak
    for target in ("run:", "test:", "lint:", "travel-smoke:", "appointment-eval:", "llm-critique:"):
        assert f"\n{target}" in texts, target


def test_env_example_parses_as_lite_settings(exported):
    from appointment_lite.settings import LiteSettings

    settings = LiteSettings(_env_file=exported / ".env.example")
    assert settings.langsmith_endpoint == "https://eu.api.smith.langchain.com"
    assert settings.langsmith_tracing is False


def test_exam_pyproject_pins_match_main_repo(exported):
    import tomllib

    exam = tomllib.loads((exported / "pyproject.toml").read_text())
    main = tomllib.loads((ROOT / "pyproject.toml").read_text())
    main_pins = {d.split("==")[0]: d for d in main["project"]["dependencies"]}
    for dep in exam["project"]["dependencies"]:
        name = dep.split("==")[0]
        assert "==" in dep, dep
        if name in main_pins:
            assert dep == main_pins[name], dep
    names = {d.split("==")[0].split("[")[0] for d in exam["project"]["dependencies"]}
    assert {"langgraph-checkpoint-sqlite", "aiosqlite", "streamlit", "httpx"} <= names
    assert not names & {"deepeval", "fastapi", "aiokafka", "psycopg", "chromadb-client"}
    dev = exam["dependency-groups"]["dev"]
    assert any(d.startswith("ruff==") for d in dev) and any(d.startswith("pytest==") for d in dev)


def test_exported_tests_pass(exported):
    """The exported suite and ruff pass on their own config (main interpreter, offline)."""
    probe = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.path[:0] = ['packages', 'apps', '.']\n"
            "import appointments, appointment_lite, observability.tracing as t\n"
            "print(appointments.__file__, appointment_lite.__file__, t.__file__)",
        ],
        cwd=exported,
        capture_output=True,
        text=True,
    )
    assert probe.returncode == 0, probe.stderr
    for path in probe.stdout.split():
        assert Path(path).resolve().is_relative_to(exported.resolve()), path

    run = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "-m",
            "not e2e and not appointment_eval",
        ],
        cwd=exported,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert run.returncode == 0, run.stdout[-4000:] + run.stderr[-2000:]
    assert " passed" in run.stdout

    lint = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "."],
        cwd=exported,
        capture_output=True,
        text=True,
    )
    assert lint.returncode == 0, lint.stdout + lint.stderr
