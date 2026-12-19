"""Fixed customer-facing texts from locales/<locale>.json (default: de)."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_DEFAULT_DIR = Path(__file__).resolve().parents[2] / "locales"


@lru_cache
def _load(locales_dir: str, locale: str = "de") -> dict[str, Any]:
    return json.loads((Path(locales_dir) / f"{locale}.json").read_text(encoding="utf-8"))


def t(key: str, locale: str = "de", **params: str) -> str:
    """Look up a dotted key, e.g. t("validation.empty"). KeyError if missing.

    `locale` selects locales/<locale>.json; en.json only covers some groups (confirm,
    errors), other keys raise KeyError there."""
    node: Any = _load(str(_DEFAULT_DIR), locale)
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(key)
        node = node[part]
    if not isinstance(node, str):
        raise KeyError(key)
    return node.format(**params) if params else node
