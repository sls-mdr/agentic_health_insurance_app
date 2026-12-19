import tomllib
from pathlib import Path

import pytest

from streamlit_ui.theme import STYLES

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]


def test_config_sets_brand_theme():
    theme = tomllib.loads((ROOT / ".streamlit/config.toml").read_text())["theme"]
    assert theme["base"] == "light" and theme["primaryColor"] == "#2f6fde"
    assert theme["backgroundColor"] == "#eef3f9"
    assert theme["sidebar"]["backgroundColor"] == "#ffffff"
    assert "Nunito Sans" in theme["font"]


def test_styles_use_only_own_key_anchors():
    assert '[class*="st-key-tech-"]' in STYLES and '[class*="st-key-answer-"]' in STYLES
    assert '[class*="st-key-user-"]' in STYLES and "TECHNIK" in STYLES and "#2b3036" in STYLES
    for internal in ("stChatMessage", "data-testid", ".css-"):
        assert internal not in STYLES


def test_tech_text_color_keeps_icons_and_alerts():
    # spans carry status icons (green check, red cross): they keep their own color
    assert '[class*="st-key-tech-"] span' not in STYLES
    # error/warning boxes inside the tech box keep their own text color
    assert ':not([role="alert"])' in STYLES


def test_hide_tech_css_hides_only_tech_boxes():
    from streamlit_ui.theme import HIDE_TECH

    assert HIDE_TECH.strip().startswith('[class*="st-key-tech-"]')
    assert "display: none" in HIDE_TECH
    assert "st-key-answer-" not in HIDE_TECH and "st-key-user-" not in HIDE_TECH
