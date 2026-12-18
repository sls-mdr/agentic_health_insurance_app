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

import structlog

from app_settings import Settings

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


def configure_tracing(settings: Settings) -> bool:
    """Turns LangSmith tracing on when it is enabled and a key is set; else off.

    Returns whether tracing is on. Never raises: tracing must not stop the API.
    """
    import langsmith as ls
    from langsmith.anonymizer import create_anonymizer

    key = settings.langsmith_api_key.get_secret_value() if settings.langsmith_api_key else ""
    if not (settings.langsmith_tracing and key):
        os.environ["LANGSMITH_TRACING"] = "false"
        ls.configure(enabled=False)
        if settings.langsmith_tracing:
            logger.warning("langsmith.disabled", reason="LANGSMITH_API_KEY is empty")
        return False
    if os.environ.pop("LANGSMITH_PROJECT", None):
        # with an agent address beside a project the SDK traces nothing at all
        logger.warning("langsmith.project_ignored", reason="agent address is used instead")
    try:
        address = ls.agent_address(settings.langsmith_agent_id,
                                   settings.langsmith_agent_environment)
        os.environ.update({
            "LANGSMITH_TRACING": "true",
            "LANGSMITH_ENDPOINT": settings.langsmith_endpoint,
            "LANGSMITH_API_KEY": key,
            "LANGSMITH_AGENT_ID": settings.langsmith_agent_id,
            "LANGSMITH_AGENT_ENVIRONMENT": settings.langsmith_agent_environment,
        })
        client = ls.Client(api_url=settings.langsmith_endpoint, api_key=key,
                           anonymizer=create_anonymizer(lambda text, _path: mask_pii(text)))
        ls.configure(client=client, enabled=True, address=address,
                     metadata={"app_profile": settings.app_profile})
    except Exception as exc:  # noqa: BLE001 - tracing is optional, the chat is not
        os.environ["LANGSMITH_TRACING"] = "false"
        logger.warning("langsmith.disabled", reason=str(exc))
        return False
    logger.info("langsmith.enabled", agent_id=settings.langsmith_agent_id,
                environment=settings.langsmith_agent_environment,
                endpoint=settings.langsmith_endpoint)
    return True
