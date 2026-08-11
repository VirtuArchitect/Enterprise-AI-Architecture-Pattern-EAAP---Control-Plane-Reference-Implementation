"""Small service-to-service clients for orchestrator integrations."""

from __future__ import annotations

import asyncio
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Optional

from eaap_shared.logging import get_logger
from eaap_shared.models import ApprovalRequest, OrchestrationRequest, OrchestrationResponse

logger = get_logger(__name__)


class ApprovalServiceClient:
    """Persist approvals through the approval workflow service."""

    def __init__(self, base_url: str, timeout_seconds: int = 10) -> None:
        parsed = urllib.parse.urlparse(base_url)
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Approval service URL must use http or https.")
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    async def persist_approval_request(
        self,
        approval: ApprovalRequest,
        request: OrchestrationRequest,
        response_context: Optional[OrchestrationResponse] = None,
    ) -> ApprovalRequest:
        payload = {
            "approval": approval.model_dump(mode="json"),
            "request": request.model_dump(mode="json"),
            "response": response_context.model_dump(mode="json") if response_context else None,
        }
        data = json.dumps(payload).encode("utf-8")

        def _post() -> bytes:
            req = urllib.request.Request(
                f"{self._base_url}/v1/approvals/persist",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=self._timeout_seconds) as response:  # nosec B310
                return response.read()

        try:
            raw = await asyncio.to_thread(_post)
            return ApprovalRequest.model_validate_json(raw)
        except urllib.error.URLError as exc:
            logger.error("Approval service request failed", exc_info=exc)
            raise
