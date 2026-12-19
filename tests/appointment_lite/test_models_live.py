"""Live check of the model list against OpenRouter (network; marker e2e, not run by default)."""

import httpx
import pytest

from appointment_lite.llm import MODELS

pytestmark = pytest.mark.e2e


def test_models_exist_on_openrouter():
    resp = httpx.get("https://openrouter.ai/api/v1/models", timeout=20)
    resp.raise_for_status()
    available = {m["id"] for m in resp.json()["data"]}
    missing = [m for m in MODELS if m not in available]
    assert not missing, missing
