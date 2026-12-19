"""Exports the standalone exam repo (lite shell + shared appointments package).

Usage: uv run python scripts/export_exam.py --target ../smeder-AE.3.6 [--strict [--allow-dirty]]

- Reads ``exam/manifest.yaml``.
- Deletes only the files the previous export listed in ``<target>/.export_manifest.json``.
- Copies the manifest's git-tracked files (never untracked or ignored ones), then writes
  ``EXPORTED_FROM`` (commit + date, dirty flag) and a new ``.export_manifest.json``.
- ``--strict``: every source must exist and the source tree must be clean (``--allow-dirty``).
- Never touches ``135.md`` (the task text) or ``.git``; refuses a target that is no git repo.
- Does not commit or push.
"""

import argparse
import glob
import json
import shutil
import subprocess
import sys
import warnings
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import yaml

MANIFEST = Path("exam") / "manifest.yaml"
STATE_FILE = ".export_manifest.json"
STAMP_FILE = "EXPORTED_FROM"
PROTECTED = {"135.md", ".git"}
SKIP_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo"}


class ExportError(RuntimeError):
    """The export cannot run (no git target, missing source, protected path)."""


def load_manifest(source_root: Path) -> dict:
    return yaml.safe_load((source_root / MANIFEST).read_text())


def _protected(rel: PurePosixPath) -> bool:
    return not rel.parts or rel.parts[0] in PROTECTED or ".." in rel.parts or rel.is_absolute()


def _fixed_prefix(pattern: str) -> PurePosixPath:
    """Part of the glob before the first wildcard; a plain file's parent directory."""
    parts = PurePosixPath(pattern).parts
    for i, part in enumerate(parts):
        if glob.has_magic(part):
            return PurePosixPath(*parts[:i])
    return PurePosixPath(*parts[:-1])


def _tracked(source_root: Path) -> set[str]:
    """Paths git tracks in ``source_root`` (untracked or ignored files are never exported)."""
    try:
        out = subprocess.run(
            ["git", "ls-files", "-z"], cwd=source_root, capture_output=True, check=True
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ExportError(f"source is not a git repository: {source_root}") from exc
    return {name for name in out.decode().split("\0") if name}


def _matches(source_root: Path, pattern: str, tracked: set[str]) -> list[Path]:
    found = []
    for name in glob.glob(pattern, root_dir=source_root, recursive=True):
        path = source_root / name
        rel = PurePosixPath(name)
        if (
            rel.as_posix() in tracked
            and path.is_file()
            and not (set(rel.parts) & SKIP_PARTS)
            and path.suffix not in SKIP_SUFFIXES
        ):
            found.append(path)
    return sorted(found)


def plan(source_root: Path, manifest: dict) -> tuple[dict[PurePosixPath, Path], list, list]:
    """(destination -> source, missing required patterns, missing optional patterns)."""
    files: dict[PurePosixPath, Path] = {}
    tracked = _tracked(source_root)
    missing_required, missing_optional = [], []
    for entry in manifest["copy"]:
        pattern, to = entry["from"], PurePosixPath(entry["to"])
        matches = _matches(source_root, pattern, tracked)
        if not matches:
            (missing_required if entry.get("required", True) else missing_optional).append(pattern)
            continue
        prefix = source_root / _fixed_prefix(pattern)
        for src in matches:
            dest = PurePosixPath(to, *src.relative_to(prefix).parts)
            if dest.parts and dest.parts[0] == ".":
                dest = PurePosixPath(*dest.parts[1:])
            if _protected(dest) or dest.as_posix() in (STATE_FILE, STAMP_FILE):
                raise ExportError(f"manifest would write a protected path: {dest}")
            files[dest] = src
    return files, missing_required, missing_optional


def _remove_previous(target: Path) -> None:
    state = target / STATE_FILE
    if not state.exists():
        return
    root = target.resolve()
    dirs: set[Path] = set()
    for name in json.loads(state.read_text()).get("files", []):
        rel = PurePosixPath(name)
        if _protected(rel):
            continue
        path = target / rel
        if not path.resolve().is_relative_to(root):
            continue
        if path.is_file() or path.is_symlink():
            path.unlink()
        dirs.update(
            p for p in path.parents if p.resolve() != root and p.resolve().is_relative_to(root)
        )
    for d in sorted(dirs, key=lambda p: len(p.parts), reverse=True):
        if d.is_dir() and not any(d.iterdir()):
            d.rmdir()


def _git_head(source_root: Path) -> tuple[str, bool]:
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=source_root, capture_output=True, text=True, check=True
        ).stdout.strip()

    try:
        return git("rev-parse", "HEAD"), bool(git("status", "--porcelain"))
    except (OSError, subprocess.CalledProcessError):
        return "unknown", False


def export(
    target: Path, *, source_root: Path, strict: bool = False, allow_dirty: bool = False
) -> list[Path]:
    """Copies the manifest into ``target``; returns the written files (absolute paths).

    Only git-tracked files are copied. ``strict``: every manifest source must exist and the
    source tree must be clean (unless ``allow_dirty``).
    """
    target, source_root = Path(target), Path(source_root)
    if not (target / ".git").exists():
        raise ExportError(f"target is not a git repository: {target}")
    if target.resolve() == source_root.resolve():
        raise ExportError("target must not be the source repository")

    files, missing_required, missing_optional = plan(source_root, load_manifest(source_root))
    commit, dirty = _git_head(source_root)
    if strict and dirty and not allow_dirty:
        raise ExportError("source tree has uncommitted changes (commit them or --allow-dirty)")
    if missing_required or (strict and missing_optional):
        missing = missing_required + (missing_optional if strict else [])
        raise ExportError("missing sources: " + ", ".join(missing))
    if missing_optional:
        warnings.warn("optional sources missing: " + ", ".join(missing_optional), stacklevel=2)

    _remove_previous(target)
    written = []
    root = target.resolve()
    for dest, src in sorted(files.items()):
        out = target / dest
        out.parent.mkdir(parents=True, exist_ok=True)
        if not out.resolve().is_relative_to(root):  # a symlink in the target points outside
            raise ExportError(f"destination leaves the target: {dest}")
        shutil.copy2(src, out)
        written.append(out)

    stamp = (
        f"commit: {commit}{' (with uncommitted changes)' if dirty else ''}\n"
        f"date: {datetime.now(UTC).isoformat(timespec='seconds')}\n"
    )
    (target / STAMP_FILE).write_text(stamp)
    listed = sorted(d.as_posix() for d in files) + [STAMP_FILE]
    (target / STATE_FILE).write_text(json.dumps({"files": listed}, indent=2) + "\n")
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", required=True, type=Path, help="path of the exam repo")
    parser.add_argument(
        "--strict", action="store_true", help="every source must exist, the source must be clean"
    )
    parser.add_argument(
        "--allow-dirty", action="store_true", help="with --strict: accept uncommitted changes"
    )
    args = parser.parse_args(argv)
    source_root = Path(__file__).resolve().parents[1]
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            written = export(
                args.target,
                source_root=source_root,
                strict=args.strict,
                allow_dirty=args.allow_dirty,
            )
    except ExportError as exc:
        print(f"export failed: {exc}", file=sys.stderr)
        return 1
    for w in caught:
        print(f"warning: {w.message}", file=sys.stderr)
    print(f"exported {len(written)} files to {args.target} (nothing committed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
