"""Optional read-only vendor API adapters for domain agents."""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx
from eaap_shared.enums import DomainType
from eaap_shared.logging import get_logger

logger = get_logger(__name__)


class VendorTelemetryClient:
    """Fetch minimal vendor telemetry when a domain endpoint is configured.

    These adapters are intentionally read-only. They let a domain recommendation
    include live vendor reachability/context without granting mutation rights to
    the agent service.
    """

    def __init__(self, timeout_seconds: float = 5.0) -> None:
        self._timeout_seconds = timeout_seconds

    async def fetch_health(self, domain: DomainType) -> dict[str, Any]:
        url = self._health_url_for(domain)
        if not url:
            return {"configured": False, "mode": "not-configured"}

        headers = self._headers_for(domain)
        last_error: Exception | None = None
        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            for attempt in range(3):
                try:
                    response = await client.get(url, headers=headers)
                    return {
                        "configured": True,
                        "reachable": response.status_code < 500,
                        "status_code": response.status_code,
                        "source": self._redact_url(url),
                    }
                except httpx.HTTPError as exc:
                    last_error = exc
                    if attempt < 2:
                        await asyncio.sleep(0.2 * (attempt + 1))

        logger.warning(
            "Vendor telemetry fetch failed",
            domain=domain.value,
            error=str(last_error),
        )
        return {
            "configured": True,
            "reachable": False,
            "error": type(last_error).__name__ if last_error else "unknown",
            "source": self._redact_url(url),
        }

    def _health_url_for(self, domain: DomainType) -> str:
        prefix = f"EAAP_VENDOR_{domain.value.upper()}"
        return (
            os.getenv(f"{prefix}_HEALTH_URL", "").strip()
            or os.getenv(f"{prefix}_BASE_URL", "").rstrip("/")
        )

    def _headers_for(self, domain: DomainType) -> dict[str, str]:
        token = os.getenv(f"EAAP_VENDOR_{domain.value.upper()}_TOKEN", "").strip()
        if not token:
            return {}
        return {"Authorization": f"Bearer {token}"}

    def _redact_url(self, url: str) -> str:
        if "@" not in url:
            return url
        scheme, _, tail = url.partition("://")
        _, _, host_path = tail.rpartition("@")
        return f"{scheme}://***@{host_path}"
