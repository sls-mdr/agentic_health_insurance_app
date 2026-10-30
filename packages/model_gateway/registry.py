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
    timeout_s: float
    max_retries: int


def private_provider_prefs(mode: str) -> dict:
    if mode == "zdr":
        return {"zdr": True, "data_collection": "deny"}
    return {"data_collection": "deny"}


class ModelRegistry:
    """Maps model roles to concrete OpenRouter models. M0: PRIVATE_DATA only."""

    def __init__(self, settings: Settings) -> None:
        self._specs = {
            ModelRole.PRIVATE_DATA: ModelSpec(
                role=ModelRole.PRIVATE_DATA,
                model_name=settings.model_private_data,
                base_url=settings.openrouter_base_url,
                provider_prefs=private_provider_prefs(settings.private_route_mode),
                timeout_s=settings.model_timeout_s,
                max_retries=settings.model_max_retries,
            ),
        }

    def spec(self, role: ModelRole) -> ModelSpec:
        return self._specs[role]


ChatFactory = Callable[[ModelSpec], BaseChatModel]


def openrouter_chat_factory(settings: Settings) -> ChatFactory:
    from langchain_openai import ChatOpenAI

    def factory(spec: ModelSpec) -> BaseChatModel:
        extra_body: dict = {"provider": spec.provider_prefs, "usage": {"include": True}}
        if spec.reasoning is not None:
            extra_body["reasoning"] = spec.reasoning
        return ChatOpenAI(
            model=spec.model_name,
            base_url=spec.base_url,
            api_key=settings.openrouter_api_key,
            timeout=spec.timeout_s,
            max_retries=spec.max_retries,
            extra_body=extra_body,
        )

    return factory
