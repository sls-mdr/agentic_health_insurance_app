from collections.abc import Callable

from langchain_core.language_models import BaseChatModel
from pydantic import BaseModel

from app_settings import Settings
from model_gateway.roles import ModelRole


class ModelSpec(BaseModel):
    role: ModelRole
    model_name: str
    base_url: str
    provider_prefs: dict
    supports_tools: bool = True
    strict_schema: bool = True
    reasoning: dict | None = None
    temperature: float | None = None  # None: provider default (reasoning models)
    timeout_s: float
    max_retries: int


REASONING_MODEL_PREFIXES = ("openai/gpt-5", "openai/o1", "openai/o3", "openai/o4")


def default_temperature(model_name: str) -> float | None:
    """Deterministic classification; reasoning models only accept the default."""
    return None if model_name.startswith(REASONING_MODEL_PREFIXES) else 0.0


def private_provider_prefs(mode: str) -> dict:
    if mode == "zdr":
        return {"zdr": True, "data_collection": "deny"}
    return {"data_collection": "deny"}


class ModelRegistry:
    """Maps model roles to concrete OpenRouter models.

    Specs are built on access so a degraded private route (probe) takes effect at once.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def spec(self, role: ModelRole) -> ModelSpec:
        s = self.settings
        common = {"base_url": s.openrouter_base_url, "timeout_s": s.model_timeout_s,
                  "max_retries": s.model_max_retries}
        if role == ModelRole.PRIVATE_DATA:
            return ModelSpec(role=role, model_name=s.model_private_data,
                             provider_prefs=private_provider_prefs(s.private_route_mode),
                             temperature=default_temperature(s.model_private_data), **common)
        if role == ModelRole.CLOUD_STANDARD:
            return ModelSpec(role=role, model_name=s.model_cloud_standard, provider_prefs={},
                             temperature=default_temperature(s.model_cloud_standard),
                             **common)
        if role == ModelRole.CLOUD_REASONING:
            return ModelSpec(role=role, model_name=s.model_cloud_reasoning, provider_prefs={},
                             reasoning={"effort": "medium"}, **common)
        raise KeyError(role)


ChatFactory = Callable[[ModelSpec], BaseChatModel]


def openrouter_chat_factory(settings: Settings) -> ChatFactory:
    from langchain_openai import ChatOpenAI

    def factory(spec: ModelSpec) -> BaseChatModel:
        extra_body: dict = {"provider": spec.provider_prefs, "usage": {"include": True}}
        if spec.reasoning is not None:
            extra_body["reasoning"] = spec.reasoning
        kwargs = {"temperature": spec.temperature} if spec.temperature is not None else {}
        return ChatOpenAI(
            **kwargs,
            model=spec.model_name,
            base_url=spec.base_url,
            api_key=settings.openrouter_api_key,
            timeout=spec.timeout_s,
            max_retries=spec.max_retries,
            extra_body=extra_body,
        )

    return factory
