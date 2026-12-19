"""Chat models via OpenRouter."""

from langchain_openai import ChatOpenAI

from appointment_lite.settings import LiteSettings

# OpenRouter IDs, several vendors (checked live by tests/appointment_lite/test_models_live.py)
MODELS: list[str] = [
    "openai/gpt-4.1-mini",
    "openai/gpt-5.4-mini",
    "google/gemini-3.5-flash",
    "anthropic/claude-haiku-4.5",
]


def make_chat(
    model: str, temperature: float, max_tokens: int, settings: LiteSettings
) -> ChatOpenAI:
    """ChatOpenAI against OpenRouter; asks OpenRouter to report the cost per call."""
    key = settings.openrouter_api_key.get_secret_value() if settings.openrouter_api_key else ""
    return ChatOpenAI(
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        api_key=key or "missing",
        base_url=settings.openrouter_base_url,
        extra_body={"usage": {"include": True}},
    )
