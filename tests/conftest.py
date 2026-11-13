import pytest

from app_settings import Settings


@pytest.fixture
def settings_stub() -> Settings:
    """Settings with dummy values; never reads .env."""
    return Settings(
        _env_file=None,
        openrouter_api_key="sk-or-test",
        model_private_data="test/private",
        model_cloud_standard="test/standard",
        model_cloud_reasoning="test/reasoning",
        database_url="postgresql+psycopg://kk:kk@localhost:5432/kk",
        checkpoint_db_url="postgresql://kk:kk@localhost:5432/kk",
    )
