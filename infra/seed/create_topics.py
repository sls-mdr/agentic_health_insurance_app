"""Create the Phase-1 Kafka topics if missing (1 partition, RF 1)."""

import asyncio

from aiokafka.admin import AIOKafkaAdminClient, NewTopic

from event_contracts import Topic


async def create_topics(bootstrap: str) -> list[str]:
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
    await admin.start()
    try:
        existing = set(await admin.list_topics())
        missing = [t.value for t in Topic if t.value not in existing]
        if missing:
            await admin.create_topics(
                [NewTopic(name=t, num_partitions=1, replication_factor=1) for t in missing]
            )
        return missing
    finally:
        await admin.close()


if __name__ == "__main__":
    import os

    print(asyncio.run(create_topics(os.environ.get("KAFKA_BOOTSTRAP", "localhost:9094"))))
