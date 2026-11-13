import pytest

from domain import UseCase
from model_gateway import ModelRegistry, ModelRole
from model_gateway.policy import POLICIES, PolicyViolation, assert_tool_allowed, role_for

pytestmark = pytest.mark.unit


def test_benefit_answers_only_private():
    assert role_for(UseCase.BENEFIT_HISTORY, "answer") == ModelRole.PRIVATE_DATA
    with pytest.raises(PolicyViolation):
        role_for(UseCase.BENEFIT_HISTORY, "rag_answer")


def test_notice_never_uses_cloud():
    assert set(POLICIES[UseCase.NOTICE_OBJECTION].roles.values()) == {ModelRole.PRIVATE_DATA}


def test_care_reasoning_for_rag_answer():
    assert role_for(UseCase.CARE_GUIDANCE, "rag_answer") == ModelRole.CLOUD_REASONING


def test_orchestration_purposes_are_private():
    assert role_for(None, "route") == role_for(None, "safety") == ModelRole.PRIVATE_DATA
    with pytest.raises(PolicyViolation):
        role_for(None, "answer")


def test_tool_not_allowed_raises():
    with pytest.raises(PolicyViolation):
        assert_tool_allowed(UseCase.BENEFIT_HISTORY, "request_callback")
    assert_tool_allowed(UseCase.BENEFIT_HISTORY, "get_benefit_history")


def test_degraded_mode_prefs(settings_stub):
    settings_stub.private_route_mode = "no_training_only"
    spec = ModelRegistry(settings_stub).spec(ModelRole.PRIVATE_DATA)
    assert spec.provider_prefs == {"data_collection": "deny"}


def test_cloud_roles_have_no_zdr(settings_stub):
    reg = ModelRegistry(settings_stub)
    assert reg.spec(ModelRole.CLOUD_STANDARD).provider_prefs == {}
    assert reg.spec(ModelRole.CLOUD_REASONING).reasoning == {"effort": "medium"}


def _not_found():
    import httpx
    import openai

    return openai.NotFoundError(
        "No endpoints found", body=None,
        response=httpx.Response(404, request=httpx.Request("POST", "http://x")))


async def test_probe_falls_back_to_no_training_only(settings_stub):
    from langchain_core.messages import AIMessage

    from model_gateway.probe import probe_private_route
    from tests.fakes import FakeChatModel

    seen_prefs = []
    fake = FakeChatModel([_not_found(), AIMessage("pong")])

    def factory(spec):
        seen_prefs.append(spec.provider_prefs)
        return fake

    reg = ModelRegistry(settings_stub)
    assert await probe_private_route(reg, factory) == "no_training_only"
    assert seen_prefs == [{"zdr": True, "data_collection": "deny"}, {"data_collection": "deny"}]
    assert reg.spec(ModelRole.PRIVATE_DATA).provider_prefs == {"data_collection": "deny"}


async def test_probe_unavailable_when_both_fail(settings_stub):
    from model_gateway.probe import probe_private_route
    from tests.fakes import FakeChatModel

    fake = FakeChatModel([_not_found(), _not_found()])
    assert await probe_private_route(ModelRegistry(settings_stub), lambda s: fake) == "unavailable"


def test_classification_roles_are_deterministic(settings_stub):
    reg = ModelRegistry(settings_stub)
    assert reg.spec(ModelRole.PRIVATE_DATA).temperature == 0.0
    assert reg.spec(ModelRole.CLOUD_STANDARD).temperature == 0.0
    assert reg.spec(ModelRole.CLOUD_REASONING).temperature is None  # not supported


def test_reasoning_models_get_no_temperature(settings_stub):
    s = settings_stub.model_copy(update={"model_private_data": "openai/gpt-5-mini"})
    assert ModelRegistry(s).spec(ModelRole.PRIVATE_DATA).temperature is None
