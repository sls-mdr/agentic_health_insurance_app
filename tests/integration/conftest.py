import os

import pytest

from data_access import make_engine, make_session_factory


@pytest.fixture
async def session():
    # DATABASE_URL alone is enough; full Settings need model keys.
    url = os.environ.get("DATABASE_URL", "postgresql+psycopg://kk:kk@localhost:5432/kk")
    engine = make_engine(url)
    async with make_session_factory(engine)() as s:
        yield s
    await engine.dispose()


@pytest.fixture
def settings():
    """Settings from .env; model names are not needed by integration tests."""
    from pydantic import ValidationError

    from app_settings import Settings

    try:
        return Settings()
    except ValidationError:
        return Settings(model_private_data="unset", model_cloud_standard="unset",
                        model_cloud_reasoning="unset")

