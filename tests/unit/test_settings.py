import pytest

from app_settings import Settings

pytestmark = pytest.mark.unit


def test_settings_read_env_and_hide_key(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret")
    monkeypatch.setenv("MODEL_PRIVATE_DATA", "a/b")
    monkeypatch.setenv("MODEL_CLOUD_STANDARD", "c/d")
    monkeypatch.setenv("MODEL_CLOUD_REASONING", "e/f")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x")
    monkeypatch.setenv("CHECKPOINT_DB_URL", "postgresql://x")
    s = Settings(_env_file=None)
    assert s.openrouter_base_url == "https://openrouter.ai/api/v1"
    assert s.embedding_model == "openai/text-embedding-3-small"
    assert "sk-or-secret" not in repr(s) and "sk-or-secret" not in s.model_dump_json()
