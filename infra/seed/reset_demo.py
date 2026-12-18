"""Demo reset: empty the database, reload the seed, recreate the Kafka topics.

ChromaDB stays untouched (the knowledge base is static). Runs only with APP_PROFILE=demo
or --force.  Usage: make reset-demo
"""

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from aiokafka.admin import AIOKafkaAdminClient  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from sqlalchemy import text  # noqa: E402

from appointments.seed_hamburg import seed_appointments  # noqa: E402
from appointments.tables import appointments_metadata  # noqa: E402
from data_access import make_engine, make_session_factory  # noqa: E402
from data_access.models import Base  # noqa: E402
from event_contracts import Topic  # noqa: E402
from infra.seed.create_topics import create_topics  # noqa: E402
from infra.seed.dataset import build_dataset, load_dataset  # noqa: E402
from infra.seed.migrate_and_seed import InfraSettings  # noqa: E402

# LangGraph checkpoint data; checkpoint_migrations keeps the schema version and stays
CHECKPOINT_TABLES = ("checkpoints", "checkpoint_blobs", "checkpoint_writes")
# appointments tables of the main schema (the package's `person` shell is not migrated).
# Truncating them drops demo bookings and conversation facts; seed facts are re-inserted.
APPOINTMENT_TABLES = tuple(t.name for t in appointments_metadata.sorted_tables
                           if t.name != "person")


class ResetReport(BaseModel):
    tables_truncated: list[str]
    topics_recreated: list[str]


async def _truncate_and_seed(database_url: str) -> list[str]:
    engine = make_engine(database_url)
    try:
        async with engine.begin() as conn:
            existing = set((await conn.execute(text(
                "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))).scalars())
            tables = [t.name for t in Base.metadata.sorted_tables if t.name in existing]
            tables += [t for t in APPOINTMENT_TABLES if t in existing]
            tables += [t for t in CHECKPOINT_TABLES if t in existing]
            quoted = ", ".join(f'"{t}"' for t in tables)
            await conn.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))
        async with make_session_factory(engine)() as session:
            await load_dataset(session, build_dataset())
            if set(APPOINTMENT_TABLES) <= existing:
                await seed_appointments(session, person_rows=False)
            await session.commit()
        return tables
    finally:
        await engine.dispose()


async def _recreate_topics(bootstrap: str) -> list[str]:
    names = [t.value for t in Topic]
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
    await admin.start()
    try:
        present = [n for n in names if n in set(await admin.list_topics())]
        if present:
            await admin.delete_topics(present)
        for _ in range(60):  # topic deletion is asynchronous in Kafka
            if not set(names) & set(await admin.list_topics()):
                break
            await asyncio.sleep(0.5)
    finally:
        await admin.close()
    for _ in range(20):  # creation can briefly fail while deletion finishes
        try:
            await create_topics(bootstrap)
            break
        except Exception:
            await asyncio.sleep(0.5)
    return names


async def reset_demo(settings: InfraSettings) -> ResetReport:
    tables = await _truncate_and_seed(settings.database_url)
    topics = (await _recreate_topics(settings.kafka_bootstrap)
              if settings.kafka_enabled else [])
    return ResetReport(tables_truncated=tables, topics_recreated=topics)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    settings = InfraSettings()
    if settings.app_profile != "demo" and "--force" not in argv:
        print("refusing to reset: APP_PROFILE is not 'demo' (use --force)")
        return 1
    report = asyncio.run(reset_demo(settings))
    print(f"truncated: {report.tables_truncated}")
    print(f"topics recreated: {report.topics_recreated}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
