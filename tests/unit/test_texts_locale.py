import json
from pathlib import Path

import pytest

from domain.texts import t

pytestmark = pytest.mark.unit

LOCALES = Path(__file__).resolve().parents[2] / "locales"


def _group(locale: str, group: str) -> set[str]:
    data = json.loads((LOCALES / f"{locale}.json").read_text(encoding="utf-8"))
    return set(data[group])


def test_default_locale_is_german_and_unchanged():
    assert t("confirm.rejected") == t("confirm.rejected", locale="de")
    assert t("benefits.none_in_period", start="a", end="b").endswith("gefunden.")


@pytest.mark.parametrize("group", ["confirm", "errors"])
def test_english_groups_have_the_german_keys(group):
    assert _group("en", group) == _group("de", group)


def test_english_texts_differ_and_format():
    assert t("confirm.question", locale="en") != t("confirm.question")
    assert "nothing" in t("confirm.rejected", locale="en").lower()


def test_missing_key_in_locale_raises():
    with pytest.raises(KeyError):
        t("notice.saved", locale="en")
