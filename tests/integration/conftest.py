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


async def list_topics(settings) -> set[str]:
    from aiokafka.admin import AIOKafkaAdminClient

    admin = AIOKafkaAdminClient(bootstrap_servers=settings.kafka_bootstrap)
    await admin.start()
    try:
        return set(await admin.list_topics())
    finally:
        await admin.close()


async def consume_event_ids(topic: str, settings, timeout_s: float = 10) -> set[str]:
    import asyncio
    import json

    from aiokafka import AIOKafkaConsumer

    consumer = AIOKafkaConsumer(topic, bootstrap_servers=settings.kafka_bootstrap,
                                auto_offset_reset="earliest", enable_auto_commit=False)
    await consumer.start()
    ids: set[str] = set()
    try:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_s
        while loop.time() < deadline:
            batch = await consumer.getmany(timeout_ms=500)
            for records in batch.values():
                ids.update(json.loads(r.value)["event_id"] for r in records)
    finally:
        await consumer.stop()
    return ids
