"""Test-only side-effect tool used to exercise confirmations."""

from pydantic import BaseModel

from domain import UseCase
from model_gateway.policy import POLICIES
from tool_contracts import ToolSpec


class EchoInput(BaseModel):
    text: str = "hallo"


class EchoOutput(BaseModel):
    echoed: str


ECHO_SPEC = ToolSpec(name="echo_side_effect", purpose="Testaktion mit Außenwirkung",
                     input_model=EchoInput, output_model=EchoOutput,
                     use_cases=frozenset({UseCase.BENEFIT_HISTORY}),
                     data_classification="internal", has_side_effect=True, timeout_s=5,
                     error_codes=frozenset({"invalid_arguments"}), idempotent=True)


def install_echo(env, monkeypatch) -> None:
    env.echo_calls = 0

    async def impl(args: EchoInput, ctx) -> EchoOutput:
        env.echo_calls += 1
        return EchoOutput(echoed=args.text)

    env.deps.tools.register(ECHO_SPEC, impl)
    policy = POLICIES[UseCase.BENEFIT_HISTORY]
    monkeypatch.setitem(POLICIES, UseCase.BENEFIT_HISTORY, policy.model_copy(update={
        "allowed_tools": policy.allowed_tools | {"echo_side_effect"},
        "confirmation_tools": policy.confirmation_tools | {"echo_side_effect"}}))


def echo_script() -> list:
    from langchain_core.messages import AIMessage

    from agent_graphs.nodes.route_intent import RouteDecision
    from domain import Intent

    return [RouteDecision(intent=Intent.BENEFIT_HISTORY, confidence=0.9),
            AIMessage("", tool_calls=[{"name": "echo_side_effect", "args": {"text": "hi"},
                                       "id": "e1"}])]
