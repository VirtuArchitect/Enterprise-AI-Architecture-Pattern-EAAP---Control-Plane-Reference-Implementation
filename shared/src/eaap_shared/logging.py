"""Structured logging configuration for EAAP services.

All log entries include correlation_id, tenant_id, domain, and service name
to support audit trail correlation across distributed services.
"""

import logging
import sys
from typing import Any, Dict, Optional

import structlog


def configure_logging(service_name: str, log_level: str = "INFO") -> None:
    """Configure structlog with JSON output and EAAP-standard fields."""

    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, log_level.upper(), logging.INFO),
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.stdlib.add_logger_name,
            structlog.processors.StackInfoRenderer(),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level.upper(), logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def bind_request_context(
    correlation_id: str,
    tenant_id: str,
    actor: str,
    service: str,
    domain: Optional[str] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    """Bind EAAP standard fields to the structlog context for the current request."""
    ctx: Dict[str, Any] = {
        "correlation_id": correlation_id,
        "tenant_id": tenant_id,
        "actor": actor,
        "service": service,
    }
    if domain:
        ctx["domain"] = domain
    if extra:
        ctx.update(extra)
    structlog.contextvars.bind_contextvars(**ctx)


def clear_request_context() -> None:
    structlog.contextvars.clear_contextvars()


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)
