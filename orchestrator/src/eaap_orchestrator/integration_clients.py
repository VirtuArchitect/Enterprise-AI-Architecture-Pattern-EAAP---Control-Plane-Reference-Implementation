"""Service integration clients used by the orchestrator pipeline."""

from __future__ import annotations

import asyncio
import os
from typing import Any

import httpx
from eaap_shared.enums import DomainType
from eaap_shared.models import (
    DomainRecommendation,
    EvidenceBundle,
    OrchestrationRequest,
    PolicyViolation,
)


async def _post_with_retries(
    client: httpx.AsyncClient,
    url: str,
    payload: dict[str, Any],
    *,
    attempts: int = 3,
) -> httpx.Response:
    """POST with bounded retries for transient service errors."""

    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            response = await client.post(url, json=payload)
            if response.status_code < 500:
                return response
            last_error = httpx.HTTPStatusError(
                f"Transient upstream error {response.status_code}",
                request=response.request,
                response=response,
            )
        except httpx.HTTPError as exc:
            last_error = exc

        if attempt < attempts - 1:
            await asyncio.sleep(0.2 * (attempt + 1))

    assert last_error is not None
    raise last_error


class EvidenceClient:
    """Retrieves supplemental evidence from the Evidence Engine."""

    def __init__(self, base_url: str | None = None, timeout_seconds: float = 10.0) -> None:
        self._base_url = (
            base_url
            or os.getenv("EVIDENCE_SERVICE_URL", "")
            or os.getenv("EVIDENCE_ENGINE_URL", "")
        ).rstrip("/")
        self._timeout_seconds = timeout_seconds

    async def retrieve(
        self,
        query: str,
        domain: DomainType,
        top_k: int = 5,
    ) -> EvidenceBundle | None:
        if not self._base_url:
            return None

        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await _post_with_retries(
                client,
                f"{self._base_url}/v1/evidence/retrieve",
                {"query": query, "domain": domain.value, "top_k": top_k},
            )
            response.raise_for_status()
            return EvidenceBundle.model_validate(response.json())


class PolicyClient:
    """Evaluates organisational policy through the Policy Engine."""

    def __init__(self, base_url: str | None = None, timeout_seconds: float = 10.0) -> None:
        self._base_url = (
            base_url
            or os.getenv("POLICY_SERVICE_URL", "")
            or os.getenv("POLICY_ENGINE_URL", "")
        ).rstrip("/")
        self._timeout_seconds = timeout_seconds

    async def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: list[DomainRecommendation],
    ) -> list[PolicyViolation]:
        if not self._base_url:
            return []

        payload: dict[str, Any] = {
            "request": request.model_dump(mode="json"),
            "recommendations": [rec.model_dump(mode="json") for rec in recommendations],
        }
        async with httpx.AsyncClient(timeout=self._timeout_seconds) as client:
            response = await _post_with_retries(
                client,
                f"{self._base_url}/v1/policy/evaluate",
                payload,
            )
            response.raise_for_status()
            body = response.json()
            return [
                PolicyViolation.model_validate(item)
                for item in body.get("violations", [])
            ]


def build_evidence_client_from_environment() -> EvidenceClient | None:
    if not (os.getenv("EVIDENCE_SERVICE_URL") or os.getenv("EVIDENCE_ENGINE_URL")):
        return None
    return EvidenceClient()


def build_policy_client_from_environment() -> PolicyClient | None:
    if not (os.getenv("POLICY_SERVICE_URL") or os.getenv("POLICY_ENGINE_URL")):
        return None
    return PolicyClient()
