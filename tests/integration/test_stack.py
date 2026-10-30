from uuid import uuid4

import pytest

from event_contracts import EventContext, KafkaEventPublisher, Topic
from tests.integration.conftest import consume_event_ids, list_topics

pytestmark = pytest.mark.integration


async def test_kafka_roundtrip(settings):
    pub = KafkaEventPublisher(settings.kafka_bootstrap)
    await pub.start()
    ctx = EventContext(correlation_id=uuid4().hex, conversation_id="it", insured_person_id=None)
    ev = ctx.new_event("assistant.response.sent", {}, actor_type="agent",
                       data_classification="internal")
    await pub.publish(ev)
    await pub.stop()
    assert ev.event_id in await consume_event_ids("customer-interactions", settings, timeout_s=10)


async def test_all_topics_exist(settings):
    assert {t.value for t in Topic} <= await list_topics(settings)
