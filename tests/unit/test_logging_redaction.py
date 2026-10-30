import json

import pytest
import structlog

from observability.logging import configure_logging, redact_processor, register_secret

pytestmark = pytest.mark.unit


def test_redacts_secret_keys_and_values(settings_stub):
    key = settings_stub.openrouter_api_key.get_secret_value()
    out = redact_processor(None, "info", {"api_key": "x", "msg": f"key {key}"})
    assert out["api_key"] == "***" and key not in out["msg"]


def test_redacts_nested_and_registered_secret():
    register_secret("plain-secret-value-123")
    out = redact_processor(None, "info", {"headers": {"Authorization": "Bearer abc"},
                                          "note": "x plain-secret-value-123 y",
                                          "password": "p", "other": "ok"})
    assert out["headers"]["Authorization"] == "***" and "plain-secret" not in out["note"]
    assert out["password"] == "***" and out["other"] == "ok"


def test_configure_logging_emits_json(capsys):
    configure_logging("INFO")
    try:
        structlog.get_logger("t").info("hello", api_key="sk-or-v1-abcdef")
    finally:
        structlog.reset_defaults()  # don't keep a logger bound to the captured stdout
    line = capsys.readouterr().out.strip().splitlines()[-1]
    data = json.loads(line)
    assert data["event"] == "hello" and data["api_key"] == "***" and "timestamp" in data
