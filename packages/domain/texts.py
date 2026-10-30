"""Fixed customer-facing texts from locales/de.json."""

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

_DEFAULT_DIR = Path(__file__).resolve().parents[2] / "locales"


@lru_cache
def _load(locales_dir: str) -> dict[str, Any]:
    return json.loads((Path(locales_dir) / "de.json").read_text(encoding="utf-8"))


def t(key: str, **params: str) -> str:
    """Look up a dotted key, e.g. t("validation.empty"). KeyError if missing."""
    node: Any = _load(str(_DEFAULT_DIR))
    for part in key.split("."):
        if not isinstance(node, dict) or part not in node:
            raise KeyError(key)
        node = node[part]
    if not isinstance(node, str):
        raise KeyError(key)
    return node.format(**params) if params else node
