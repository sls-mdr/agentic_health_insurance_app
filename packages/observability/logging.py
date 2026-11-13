"""Structured JSON logs (structlog) with secret redaction (Spec 4.12)."""

import logging
import re
import sys
from typing import Any

import structlog

_SECRET_KEY = re.compile(r"(?i)(api_key|authorization|password|secret|token)$")
_OPENROUTER_KEY = re.compile(r"sk-or-[A-Za-z0-9_\-]+")
_SECRETS: set[str] = set()


def register_secret(value: str) -> None:
    """Make an exact secret value (e.g. the configured API key) redactable."""
    if value:
        _SECRETS.add(value)


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        out = _OPENROUTER_KEY.sub("***", value)
        for secret in _SECRETS:
            out = out.replace(secret, "***")
        return out
    if isinstance(value, dict):
        return {k: "***" if _SECRET_KEY.search(str(k)) else _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return type(value)(_clean(v) for v in value)
    return value


def redact_processor(logger: Any, method: str, event_dict: dict) -> dict:
    return _clean(event_dict)


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level, force=True)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            structlog.processors.format_exc_info,
            redact_processor,
            structlog.processors.JSONRenderer(ensure_ascii=False),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.getLevelName(level)),
        logger_factory=structlog.PrintLoggerFactory(sys.stdout),
        cache_logger_on_first_use=False,
    )
