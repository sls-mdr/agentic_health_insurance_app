from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceSettings(BaseSettings):
    """The subset of settings the worker needs; no model keys required."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    kafka_bootstrap: str = "localhost:9094"
    service_group_id: str = "service-cockpit"
    # events from these senders are test traffic (make demo-check) and never reach the cockpit
    ignored_sources: frozenset[str] = frozenset({"demo-check"})
