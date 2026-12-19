"""LangSmith tracing for the agent (optional, off without an API key).

Traces go to the agent address LANGSMITH_AGENT_ID / LANGSMITH_AGENT_ENVIRONMENT
(default `krankenkassen-app` / `local`) at the EU endpoint. LangChain and LangGraph runs
are traced automatically once the SDK is configured; the graph adds a run name and the
conversation id as metadata (orchestrator_api.service).

Privacy: a trace holds the conversation, the graph state and the model calls, including
those of the PRIVATE_DATA route. All data in this prototype is fictional. Before the
client sends a run, an anonymizer masks identifiers that must never leave the system
(insurance number, IBAN, e-mail, phone). Names and addresses are not masked: real
operation would need a data processing agreement or a self-hosted LangSmith.
"""

import os
import re
from typing import Protocol

import structlog
from pydantic import SecretStr

logger = structlog.get_logger("observability.tracing")

# order matters: the IBAN rule runs before the phone rule, which would eat its digits
PII_RULES = [
    (re.compile(r"\bDE\d{2}(?: ?\d{4}){4} ?\d{2}\b"), "<iban>"),
    (re.compile(r"\b[A-Z]\d{9}\b"), "<versichertennummer>"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "<email>"),
    (re.compile(r"(?<![\w-])(?:\+49|0)[1-9][\d /-]{6,}\d"), "<telefon>"),
]


def mask_pii(text: str) -> str:
    for pattern, replacement in PII_RULES:
        text = pattern.sub(replacement, text)
    return text


class _TracingSettings(Protocol):
    """The settings fields configure_tracing reads (the main repo's Settings has them)."""

    langsmith_tracing: bool
    langsmith_api_key: SecretStr | None
    langsmith_endpoint: str
    langsmith_agent_id: str
    langsmith_agent_environment: str
    app_profile: str


def configure_tracing(settings: _TracingSettings) -> bool:
    """Turns LangSmith tracing on when it is enabled and a key is set; else off.

    Returns whether tracing is on. Never raises: tracing must not stop the API.
    """
    key = settings.langsmith_api_key.get_secret_value() if settings.langsmith_api_key else ""
    return configure_langsmith(
        enabled=settings.langsmith_tracing,
        api_key=key,
        endpoint=settings.langsmith_endpoint,
        agent_id=settings.langsmith_agent_id,
        environment=settings.langsmith_agent_environment,
        metadata={"app_profile": settings.app_profile},
    )


def configure_langsmith(
    *, enabled: bool, api_key: str, endpoint: str, agent_id: str, environment: str, metadata: dict
) -> bool:
    """Settings-free core of configure_tracing (also used by apps/appointment_lite).

    Returns whether tracing is on. Never raises. Never sets LANGSMITH_PROJECT: with an
    agent address beside a project the SDK traces nothing at all.
    """
    import langsmith as ls
    from langsmith.anonymizer import create_anonymizer

    if not (enabled and api_key):
        os.environ["LANGSMITH_TRACING"] = "false"
        ls.configure(enabled=False)
        if enabled:
            logger.warning("langsmith.disabled", reason="LANGSMITH_API_KEY is empty")
        return False
    if os.environ.pop("LANGSMITH_PROJECT", None):
        logger.warning("langsmith.project_ignored", reason="agent address is used instead")
    try:
        address = ls.agent_address(agent_id, environment)
        os.environ.update(
            {
                "LANGSMITH_TRACING": "true",
                "LANGSMITH_ENDPOINT": endpoint,
                "LANGSMITH_API_KEY": api_key,
                "LANGSMITH_AGENT_ID": agent_id,
                "LANGSMITH_AGENT_ENVIRONMENT": environment,
            }
        )
        client = ls.Client(
            api_url=endpoint,
            api_key=api_key,
            anonymizer=create_anonymizer(lambda text, _path: mask_pii(text)),
        )
        ls.configure(client=client, enabled=True, address=address, metadata=dict(metadata))
    except Exception as exc:  # noqa: BLE001 - tracing is optional, the chat is not
        os.environ["LANGSMITH_TRACING"] = "false"
        logger.warning("langsmith.disabled", reason=str(exc))
        return False
    logger.info("langsmith.enabled", agent_id=agent_id, environment=environment, endpoint=endpoint)
    return True
