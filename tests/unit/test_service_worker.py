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


async def test_events_from_ignored_sources_are_skipped(fake_factory):
    ctx = EventContext(correlation_id="c", conversation_id="k", insured_person_id="P005")
    test_event = ctx.new_event("callback.requested", {"callback_id": "CB-T"}, actor_type="tool",
                               data_classification="internal", source_service="demo-check")
    raw = test_event.model_dump_json().encode()
    assert await process_batch([("domain-events", raw)], fake_factory, FakeRepo,
                               ignored_sources=frozenset({"demo-check"})) == 0
    assert await process_batch([("domain-events", raw)], fake_factory, FakeRepo) == 1


def test_default_settings_ignore_demo_check():
    from service_worker.settings import ServiceSettings

    assert "demo-check" in ServiceSettings(database_url="x").ignored_sources


def test_parse_skips_tombstone():
    assert parse(None) is None


class BrokenRepo(FakeRepo):
    async def record(self, event, topic) -> bool:
        from sqlalchemy.exc import DataError

        if event.payload.get("bad"):
            raise DataError("INSERT", {}, Exception("invalid byte sequence"))
        return await super().record(event, topic)


class DownRepo(FakeRepo):
    async def record(self, event, topic) -> bool:
        from sqlalchemy.exc import OperationalError

        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


async def test_event_the_database_rejects_is_skipped(fake_factory):
    bad = valid_event_bytes("document.uploaded", {"bad": True})
    good = valid_event_bytes("assistant.response.sent", {})
    assert await process_batch([("domain-events", bad), ("customer-interactions", good)],
                               fake_factory, BrokenRepo) == 1


async def test_database_down_is_raised_so_offsets_stay_uncommitted(fake_factory):
    from sqlalchemy.exc import OperationalError

    with pytest.raises(OperationalError):
        await process_batch([("domain-events", valid_event_bytes("document.uploaded", {}))],
                            fake_factory, DownRepo)
