import os

import langsmith as ls
import pytest
from langsmith import run_trees, utils
from pydantic import SecretStr

from app_settings import Settings
from observability.tracing import configure_tracing, mask_pii

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def _restore_tracing(monkeypatch):
    for name in ("LANGSMITH_TRACING", "LANGSMITH_API_KEY", "LANGSMITH_ENDPOINT",
                 "LANGSMITH_AGENT_ID", "LANGSMITH_AGENT_ENVIRONMENT", "LANGSMITH_PROJECT"):
        monkeypatch.delenv(name, raising=False)
    yield
    ls.configure(enabled=False)
    for name in ("LANGSMITH_TRACING", "LANGSMITH_API_KEY", "LANGSMITH_ENDPOINT",
                 "LANGSMITH_AGENT_ID", "LANGSMITH_AGENT_ENVIRONMENT"):
        os.environ.pop(name, None)
    utils.get_env_var.cache_clear()


def _settings(**kw) -> Settings:
    # model_construct keeps the field defaults and skips the required DB/model fields
    return Settings.model_construct(**kw)


def test_off_without_key():
    assert configure_tracing(_settings(langsmith_tracing=True)) is False
    assert os.environ["LANGSMITH_TRACING"] == "false"


def test_off_when_not_enabled():
    s = _settings(langsmith_tracing=False, langsmith_api_key=SecretStr("lsv2_test"))
    assert configure_tracing(s) is False


def test_on_sets_eu_endpoint_and_agent_address(monkeypatch):
    monkeypatch.setenv("LANGSMITH_PROJECT", "old-project")
    s = _settings(langsmith_tracing=True, langsmith_api_key=SecretStr("lsv2_test"))
    assert configure_tracing(s) is True
    assert os.environ["LANGSMITH_ENDPOINT"] == "https://eu.api.smith.langchain.com"
    assert os.environ["LANGSMITH_AGENT_ID"] == "krankenkassen-app"
    assert os.environ["LANGSMITH_AGENT_ENVIRONMENT"] == "local"
    assert "LANGSMITH_PROJECT" not in os.environ  # would silence all traces
    client = run_trees.get_cached_client()
    assert client.api_url == "https://eu.api.smith.langchain.com"


def test_invalid_agent_id_disables_instead_of_raising():
    s = _settings(langsmith_tracing=True, langsmith_api_key=SecretStr("lsv2_test"),
                  langsmith_agent_id="Not Valid!")
    assert configure_tracing(s) is False


def test_mask_pii():
    text = ("KVNR A123456789, IBAN DE89 3704 0044 0532 0130 00, "
            "mail jana@example.org, Tel. 040 1234567")
    masked = mask_pii(text)
    assert "A123456789" not in masked and "<versichertennummer>" in masked
    assert "DE89" not in masked and "<iban>" in masked
    assert "jana@example.org" not in masked and "<email>" in masked
    assert "1234567" not in masked and "<telefon>" in masked
    assert mask_pii("Termin am 2026-12-18 um 10:30") == "Termin am 2026-12-18 um 10:30"


def test_anonymizer_masks_nested_run_payload():
    from langsmith.anonymizer import create_anonymizer
    anonymize = create_anonymizer(lambda text, _path: mask_pii(text))
    run = {"messages": [{"content": "Meine KVNR ist A123456789"}], "n": 3}
    assert anonymize(run) == {"messages": [{"content": "Meine KVNR ist <versichertennummer>"}],
                              "n": 3}
