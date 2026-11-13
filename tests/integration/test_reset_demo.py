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
    assert "callback_request" in report.tables_truncated


def test_refuses_outside_demo_profile(monkeypatch):
    from infra.seed import reset_demo as module

    monkeypatch.setenv("APP_PROFILE", "local")
    assert module.main([]) == 1
