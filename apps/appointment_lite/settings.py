"""Settings of the lite shell (from the environment and .env)."""

from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from observability.tracing import configure_langsmith


class LiteSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openrouter_api_key: SecretStr | None = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    db_path: str = "data/app.db"
    default_model: str = "openai/gpt-4.1-mini"
    # LangSmith tracing, as in the main repo; off without an API key
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_endpoint: str = "https://eu.api.smith.langchain.com"
    langsmith_agent_id: str = "appointments-hamburg"
    langsmith_agent_environment: Literal["local", "development", "staging", "production"] = "local"


def configure_lite_tracing(settings: LiteSettings) -> bool:
    """Turns LangSmith on when enabled and a key is set. Never raises."""
    key = settings.langsmith_api_key.get_secret_value() if settings.langsmith_api_key else ""
    return configure_langsmith(
        enabled=settings.langsmith_tracing,
        api_key=key,
        endpoint=settings.langsmith_endpoint,
        agent_id=settings.langsmith_agent_id,
        environment=settings.langsmith_agent_environment,
        metadata={"app": "appointment_lite"},
    )
