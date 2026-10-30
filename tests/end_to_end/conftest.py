import json

import httpx
import pytest

from app_settings import Settings
from tests.support.kafka import read_events


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings()


@pytest.fixture
def api(settings):
    with httpx.Client(base_url=settings.api_base_url, timeout=180) as client:
        yield client


def ndjson(response: httpx.Response) -> list[dict]:
    assert response.status_code == 200, response.text
    return [json.loads(line) for line in response.iter_lines() if line]


def correlation_of(resp, settings, timeout_s: float = 15) -> str:
    """Correlation ID of the latest turn of this conversation (from its first event)."""
    import asyncio

    def found(evs):
        return any(e.event_type == "assistant.response.sent"
                   and e.conversation_id == resp.conversation_id for e in evs)

    events = asyncio.run(read_events(settings, ["customer-interactions"], timeout_s, found))
    received = [e for e in events if e.conversation_id == resp.conversation_id
                and e.event_type == "customer.message.received"]
    return received[-1].correlation_id
