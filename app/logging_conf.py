import logging
import sys
from typing import Any

import structlog

from app.config import get_settings


def _add_logger_name(logger: Any, method_name: str, event_dict: dict[str, Any]) -> dict[str, Any]:
    # structlog.stdlib.add_logger_name reads logger.name, which only exists on
    # stdlib Logger objects.  PrintLogger (used by PrintLoggerFactory) has no
    # .name attribute, so that processor crashes on the first log call.
    # This version is safe for both: it reads record.name when a stdlib LogRecord
    # is present (structured stdlib integration), and does nothing otherwise.
    record = event_dict.get("_record")
    if record is not None:
        event_dict["logger"] = record.name
    return event_dict


def configure_logging() -> None:
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    is_prod = settings.env in ("prod", "production")

    shared_processors: list[Any] = [
        structlog.contextvars.merge_contextvars,
        _add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
    ]

    renderer: Any = structlog.processors.JSONRenderer() if is_prod else structlog.dev.ConsoleRenderer()

    structlog.configure(
        processors=[*shared_processors, renderer],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=level,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    return structlog.get_logger(name)


def log_llm_call(
    logger: structlog.BoundLogger,
    *,
    agent: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    cost_usd: float,
    latency_ms: float,
    request_id: str,
) -> None:
    logger.info(
        "llm_call",
        agent=agent,
        model=model,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=cost_usd,
        latency_ms=latency_ms,
        request_id=request_id,
    )
