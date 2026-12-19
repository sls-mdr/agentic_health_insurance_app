"""Idempotent startup job: migrate, seed, create topics, set up checkpoint tables."""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver  # noqa: E402
from pydantic_settings import BaseSettings, SettingsConfigDict  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

from appointments.seed_hamburg import seed_appointments  # noqa: E402
from data_access import make_engine, make_session_factory  # noqa: E402
from data_access.models import InsuredPerson  # noqa: E402
from infra.seed.create_topics import create_topics  # noqa: E402
from infra.seed.dataset import build_dataset, load_dataset  # noqa: E402


class InfraSettings(BaseSettings):
    """The subset of settings this job needs; no model keys required."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    checkpoint_db_url: str
    kafka_bootstrap: str = "localhost:9094"
    # false in light mode (make up-light): no Kafka container, the topics are skipped
    kafka_enabled: bool = True
    app_profile: str = "local"


def migrate() -> None:
    cfg = Config(str(ROOT / "infra/migrations/alembic.ini"))
    command.upgrade(cfg, "head")


async def seed_if_empty(database_url: str) -> bool:
    engine = make_engine(database_url)
    try:
        async with make_session_factory(engine)() as session:
            count = await session.scalar(select(func.count()).select_from(InsuredPerson))
            if count:
                return False
            await load_dataset(session, build_dataset())
            await seed_appointments(session, person_rows=False)
            await session.commit()
            return True
    finally:
        await engine.dispose()


async def setup_checkpointer(url: str) -> None:
    async with AsyncPostgresSaver.from_conn_string(url) as saver:
        await saver.setup()


async def main_async(s: InfraSettings) -> None:
    print("seeded:", await seed_if_empty(s.database_url))
    if s.kafka_enabled:
        print("topics created:", await create_topics(s.kafka_bootstrap))
    else:
        print("topics skipped: KAFKA_ENABLED=false (light mode)")
    await setup_checkpointer(s.checkpoint_db_url)
    print("checkpointer ready")


def main() -> None:
    s = InfraSettings()
    migrate()  # alembic env runs its own event loop, so it must run outside ours
    asyncio.run(main_async(s))
    from infra.seed.ingest_knowledge import main as ingest

    ingest()  # last: needs Chroma and the OpenRouter key; skips unchanged chunks


if __name__ == "__main__":
    main()
