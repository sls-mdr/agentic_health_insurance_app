from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openrouter_api_key: SecretStr
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    model_private_data: str
    model_cloud_standard: str
    model_cloud_reasoning: str
    embedding_model: str = "openai/text-embedding-3-small"
    private_route_mode: Literal["zdr", "no_training_only"] = "zdr"
    database_url: str
    checkpoint_db_url: str
    chroma_host: str = "localhost"
    chroma_port: int = 8001
    kafka_bootstrap: str = "localhost:9094"
    # per insured person: a burst of 10 messages, then one every 5 s
    rate_limit_capacity: int = 10
    rate_limit_refill_per_s: float = 0.2
    # per client IP, across all profiles and sessions. Behind Streamlit every browser shares
    # the Streamlit container's IP, so this is also the cap for the whole UI.
    rate_limit_ip_capacity: int = 60
    rate_limit_ip_refill_per_s: float = 1.0
    # gate before the LLM grader; measured in docs/rag_tuning.md (recalibrate per embedding)
    rag_min_score: float = 0.45
    # vector search plus BM25 keyword search, fused with RRF (docs/hybrid_search.md)
    rag_hybrid: bool = True
    # LangSmith tracing (packages/observability/tracing.py); off without an API key
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_endpoint: str = "https://eu.api.smith.langchain.com"
    langsmith_agent_id: str = "krankenkassen-app"
    langsmith_agent_environment: Literal["local", "development", "staging", "production"] = "local"
    model_timeout_s: float = 60.0
    model_max_retries: int = 2
    locales_dir: Path = Path("locales")
    app_profile: Literal["local", "demo"] = "local"
    api_base_url: str = "http://localhost:8000"
    # test-only; honoured only when app_profile == "local"
    capture_cloud_prompts: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
