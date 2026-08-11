"""Service clients used by the execution gateway."""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request

from eaap_shared.logging import get_logger
from eaap_shared.models import AuditEvent

logger = get_logger(__name__)


class AuditServiceClient:
    """Write audit events to the audit service without adding an HTTP dependency."""

    def __init__(self, base_url: str, timeout_seconds: int = 10) -> None:
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Audit service URL must use http or https.")
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    async def write(self, event: AuditEvent) -> None:
        payload = json.dumps({"event": event.model_dump(mode="json")}).encode("utf-8")

        def _post() -> None:
            req = urllib.request.Request(
                f"{self._base_url}/v1/audit/events",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self._timeout_seconds):  # nosec B310
                return None

        try:
            await asyncio.to_thread(_post)
        except urllib.error.URLError as exc:
            logger.error("Audit service request failed", exc_info=exc)
            raise
