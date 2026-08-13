"""Shared observability helpers for EAAP FastAPI services."""

from __future__ import annotations

from fastapi import FastAPI

from .logging import get_logger

logger = get_logger(__name__)


def instrument_fastapi_app(app: FastAPI, service_name: str) -> None:
    """Expose Prometheus-compatible metrics when the instrumentator is installed."""
    try:
        from prometheus_fastapi_instrumentator import Instrumentator
    except ImportError:
        logger.warning(
            "Prometheus instrumentation unavailable",
            service=service_name,
            dependency="prometheus-fastapi-instrumentator",
        )
        return

    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        should_respect_env_var=False,
        excluded_handlers=["/health"],
        env_var_name="ENABLE_METRICS",
    ).instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)
