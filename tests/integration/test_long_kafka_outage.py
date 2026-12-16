"""A Kafka outage longer than aiokafka's 40 s request timeout, as it can happen in a live demo.

Both running workers have to recover on their own. Takes about two minutes and pauses Kafka,
so it is not part of `make demo-check`.
"""

import asyncio

import pytest
from aiokafka import AIOKafkaConsumer, TopicPartition

from event_contracts import Topic
from tests.integration.test_outbox_delivery import (  # noqa: F401  (outbox is a fixture)
    ids_in_kafka,
    outbox,
    wait_until_published,
)
from tests.support.kafka import kafka_paused

pytestmark = pytest.mark.integration

OUTAGE_S = 100
TOPIC = TopicPartition(Topic.CUSTOMER_INTERACTIONS.value, 0)


async def lag_of_service_worker(settings) -> int:
    """Uncommitted events of the running service-worker. Only reads offsets, never joins."""
    consumer = AIOKafkaConsumer(bootstrap_servers=settings.kafka_bootstrap,
                                group_id="service-cockpit", enable_auto_commit=False)
    await consumer.start()
    try:
        consumer.assign([TOPIC])
        end = (await consumer.end_offsets([TOPIC]))[TOPIC]
        return end - (await consumer.committed(TOPIC) or 0)
    finally:
        await consumer.stop()


async def test_both_workers_recover_from_a_long_outage(outbox, settings):  # noqa: F811
    publisher, events, unpublished = outbox
    sent = events(5)
    with kafka_paused():
        for e in sent:
            await publisher.publish(e)
        await asyncio.sleep(OUTAGE_S)
        assert await unpublished() == 5
    await wait_until_published(unpublished, 60)
    ids = [e.event_id for e in sent]
    assert await ids_in_kafka(settings, ids, 60) == ids

    loop = asyncio.get_running_loop()
    deadline = loop.time() + 60
    while (lag := await lag_of_service_worker(settings)) > 0:
        assert loop.time() < deadline, f"service-worker did not catch up, lag {lag}"
        await asyncio.sleep(1)
