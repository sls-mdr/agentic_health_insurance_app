"""Fixed DE/EN texts loaded from locales/<lang>.json (flat dotted keys)."""

import json
from functools import cache
from pathlib import Path

from appointments.models import Lang

_LOCALES = Path(__file__).parent / "locales"


@cache
def _load(lang: Lang) -> dict[str, str]:
    return json.loads((_LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


def keys(lang: Lang) -> set[str]:
    return set(_load(lang))


def tt(key: str, lang: Lang, **params: object) -> str:
    """Return the text for key, formatted with params. Unknown key raises KeyError."""
    return _load(lang)[key].format(**params)
