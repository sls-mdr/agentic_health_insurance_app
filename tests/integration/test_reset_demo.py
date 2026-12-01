import pytest

from event_contracts import Topic
from infra.seed.reset_demo import reset_demo
from tests.integration.conftest import add_callback_row, count_all_callbacks, count_persons

pytestmark = pytest.mark.integration


async def test_reset_restores_seed(settings_demo):
    await add_callback_row("P005")
    report = await reset_demo(settings_demo)
    assert await count_all_callbacks("P005") == 0 and await count_persons() == 50
    assert set(report.topics_recreated) == {t.value for t in Topic}
    assert {"callback_request", "audit_outbox", "master_data_history"} <= \
        set(report.tables_truncated)


def test_refuses_outside_demo_profile(monkeypatch):
    from infra.seed import reset_demo as module

    monkeypatch.setenv("APP_PROFILE", "local")
    assert module.main([]) == 1


async def test_reset_rewinds_service_consumer_group(settings_demo):
    from aiokafka import AIOKafkaConsumer
    from aiokafka.admin import AIOKafkaAdminClient

    from event_contracts import EventContext, KafkaEventPublisher

    # the group has read past some events, as the service worker does
    publisher = KafkaEventPublisher(settings_demo.kafka_bootstrap)
    await publisher.start()
    ctx = EventContext(correlation_id="TEST-r", conversation_id="TEST-r", insured_person_id=None)
    await publisher.publish(ctx.new_event("document.uploaded", {}, actor_type="customer",
                                          data_classification="internal",
                                          source_service="demo-check"))
    await publisher.stop()
    consumer = AIOKafkaConsumer(Topic.DOMAIN_EVENTS.value,
                                bootstrap_servers=settings_demo.kafka_bootstrap,
                                group_id="service-cockpit", enable_auto_commit=False,
                                auto_offset_reset="earliest")
    await consumer.start()
    await consumer.getmany(timeout_ms=2000)
    await consumer.commit()
    await consumer.stop()

    report = await reset_demo(settings_demo)
    admin = AIOKafkaAdminClient(bootstrap_servers=settings_demo.kafka_bootstrap)
    await admin.start()
    try:
        offsets = await admin.list_consumer_group_offsets("service-cockpit")
    finally:
        await admin.close()
    # Kafka drops the group's positions together with the deleted topics, so after the
    # reset the worker (auto_offset_reset="earliest") starts at the beginning of the new topics
    assert all(meta.offset <= 0 for meta in offsets.values())
    assert "service_inbox" in report.tables_truncated
