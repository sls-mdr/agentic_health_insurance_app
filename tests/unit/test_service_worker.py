import pytest

from event_contracts import EventContext
from service_worker.worker import parse, process_batch

pytestmark = pytest.mark.unit


def valid_event_bytes(event_type: str, payload: dict) -> bytes:
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id="P005")
    e = ctx.new_event(event_type, payload, actor_type="tool", data_classification="internal")
    return e.model_dump_json().encode()


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def commit(self):
        pass


class FakeRepo:
    seen: set[str] = set()

    def __init__(self, session) -> None:
        pass

    async def record(self, event, topic) -> bool:
        if event.event_id in FakeRepo.seen:
            return False
        FakeRepo.seen.add(event.event_id)
        return True


@pytest.fixture
def fake_factory():
    FakeRepo.seen = set()
    return FakeSession


def test_parse_rejects_garbage():
    assert parse(b"not json") is None and parse(b'{"x": 1}') is None
    assert parse(valid_event_bytes("assistant.response.sent", {})) is not None


async def test_duplicate_delivery_is_recorded_once(fake_factory):
    raw = valid_event_bytes("callback.requested", {"callback_id": "CB-1"})
    batch = [("domain-events", raw), ("domain-events", raw)]
    assert await process_batch(batch, fake_factory, FakeRepo) == 1


async def test_garbage_is_skipped_and_rest_processed(fake_factory):
    good = valid_event_bytes("assistant.response.sent", {})
    batch = [("customer-interactions", b"{"), ("customer-interactions", good)]
    assert await process_batch(batch, fake_factory, FakeRepo) == 1
