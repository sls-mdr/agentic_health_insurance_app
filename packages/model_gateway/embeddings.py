from langchain_openai import OpenAIEmbeddings

from app_settings import Settings


def make_embeddings(settings: Settings) -> OpenAIEmbeddings:
    """Embeddings through OpenRouter (no local model server)."""
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        base_url=settings.openrouter_base_url,
        api_key=settings.openrouter_api_key,
        check_embedding_ctx_length=False,
        timeout=settings.model_timeout_s,
        max_retries=settings.model_max_retries,
    )
