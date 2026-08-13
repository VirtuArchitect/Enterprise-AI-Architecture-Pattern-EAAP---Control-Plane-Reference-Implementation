"""Domain agent registry implementations for orchestrator delegation."""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from typing import Any, Mapping, Protocol

import httpx
from eaap_shared.enums import DomainType
from eaap_shared.logging import get_logger
from eaap_shared.messaging.bus import Subjects, get_bus
from eaap_shared.models import DomainRecommendation, OrchestrationRequest

logger = get_logger(__name__)


class DomainAgentRegistryError(RuntimeError):
    """Raised when a configured domain agent cannot produce a valid response."""


class DomainAgentRegistry(Protocol):
    """Delegates orchestration requests to domain-specific agents."""

    async def delegate(
        self,
        request: OrchestrationRequest,
        domains: list[DomainType],
    ) -> list[DomainRecommendation]:
        """Return one canonical recommendation per requested domain."""


@dataclass(frozen=True)
class DomainAgentEndpoint:
    """HTTP endpoint for one domain agent."""

    domain: DomainType
    url: str


class HttpDomainAgentRegistry:
    """Calls real domain agents over HTTP and validates their EAAP responses."""

    def __init__(
        self,
        endpoints: Mapping[DomainType, str],
        *,
        timeout_seconds: float = 10.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._endpoints = {
            domain: DomainAgentEndpoint(domain=domain, url=url.rstrip("/"))
            for domain, url in endpoints.items()
        }
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    async def delegate(
        self,
        request: OrchestrationRequest,
        domains: list[DomainType],
    ) -> list[DomainRecommendation]:
        missing = [domain.value for domain in domains if domain not in self._endpoints]
        if missing:
            raise DomainAgentRegistryError(
                "No domain agent endpoint configured for: " + ", ".join(missing)
            )

        async with httpx.AsyncClient(
            timeout=self._timeout_seconds,
            transport=self._transport,
        ) as client:
            return await asyncio.gather(
                *(self._call_agent(client, request, domain) for domain in domains)
            )

    async def _call_agent(
        self,
        client: httpx.AsyncClient,
        request: OrchestrationRequest,
        domain: DomainType,
    ) -> DomainRecommendation:
        endpoint = self._endpoints[domain]
        payload = {
            "domain": domain.value,
            "request": request.model_dump(mode="json"),
        }
        headers = {
            "X-Correlation-ID": request.correlation_id,
            "X-EAAP-Domain": domain.value,
            "X-EAAP-Tenant-ID": request.tenant_id,
            "X-EAAP-Submitted-By": request.submitted_by,
        }

        try:
            await self._publish_delegation_event(request, domain, payload)
            response = await self._post_with_retries(
                client,
                endpoint.url,
                payload,
                headers,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise DomainAgentRegistryError(
                f"Domain agent '{domain.value}' call failed: {exc}"
            ) from exc

        try:
            body: dict[str, Any] = response.json()
        except ValueError as exc:
            raise DomainAgentRegistryError(
                f"Domain agent '{domain.value}' returned non-JSON response."
            ) from exc

        recommendation_payload = body.get("recommendation", body)
        try:
            recommendation = DomainRecommendation.model_validate(recommendation_payload)
        except Exception as exc:
            raise DomainAgentRegistryError(
                f"Domain agent '{domain.value}' returned an invalid recommendation: {exc}"
            ) from exc

        if recommendation.domain != domain:
            raise DomainAgentRegistryError(
                f"Domain agent '{domain.value}' returned recommendation for "
                f"'{recommendation.domain.value}'."
            )
        if recommendation.correlation_id != request.correlation_id:
            raise DomainAgentRegistryError(
                f"Domain agent '{domain.value}' returned correlation_id "
                f"'{recommendation.correlation_id}', expected '{request.correlation_id}'."
            )

        await self._publish_response_event(request, recommendation)
        return recommendation

    async def _post_with_retries(
        self,
        client: httpx.AsyncClient,
        url: str,
        payload: dict[str, Any],
        headers: dict[str, str],
        attempts: int = 3,
    ) -> httpx.Response:
        last_error: httpx.HTTPError | None = None
        for attempt in range(attempts):
            try:
                response = await client.post(url, json=payload, headers=headers)
                if response.status_code < 500:
                    return response
                last_error = httpx.HTTPStatusError(
                    f"Transient domain agent error {response.status_code}",
                    request=response.request,
                    response=response,
                )
            except httpx.HTTPError as exc:
                last_error = exc

            if attempt < attempts - 1:
                await asyncio.sleep(0.2 * (attempt + 1))

        assert last_error is not None
        raise last_error

    async def _publish_delegation_event(
        self,
        request: OrchestrationRequest,
        domain: DomainType,
        payload: dict[str, Any],
    ) -> None:
        try:
            bus = await get_bus()
            await bus.publish(
                Subjects.domain_delegate(domain.value),
                {
                    "correlation_id": request.correlation_id,
                    "tenant_id": request.tenant_id,
                    "submitted_by": request.submitted_by,
                    "domain": domain.value,
                    "payload": payload,
                },
            )
        except Exception as exc:
            logger.debug(
                "Domain delegation event publish skipped",
                domain=domain.value,
                error=str(exc),
            )

    async def _publish_response_event(
        self,
        request: OrchestrationRequest,
        recommendation: DomainRecommendation,
    ) -> None:
        try:
            bus = await get_bus()
            await bus.publish(
                Subjects.domain_response(recommendation.domain.value),
                {
                    "correlation_id": request.correlation_id,
                    "tenant_id": request.tenant_id,
                    "recommendation": recommendation.model_dump(mode="json"),
                },
            )
        except Exception as exc:
            logger.debug(
                "Domain response event publish skipped",
                domain=recommendation.domain.value,
                error=str(exc),
            )


def build_domain_registry_from_environment() -> DomainAgentRegistry | None:
    """Build the configured registry, or None when no real agents are configured."""

    raw_endpoints = os.getenv("EAAP_DOMAIN_AGENT_ENDPOINTS", "").strip()
    if not raw_endpoints:
        return None

    timeout_seconds = float(os.getenv("EAAP_DOMAIN_AGENT_TIMEOUT_SECONDS", "10"))
    return HttpDomainAgentRegistry(
        _parse_endpoint_mapping(raw_endpoints),
        timeout_seconds=timeout_seconds,
    )


def _parse_endpoint_mapping(raw_endpoints: str) -> dict[DomainType, str]:
    """Parse JSON or comma-separated domain=url endpoint mappings."""

    if raw_endpoints.startswith("{"):
        parsed = json.loads(raw_endpoints)
    else:
        parsed = {}
        for item in raw_endpoints.split(","):
            if not item.strip():
                continue
            domain, separator, url = item.partition("=")
            if not separator:
                raise ValueError(
                    "EAAP_DOMAIN_AGENT_ENDPOINTS entries must use domain=url format."
                )
            parsed[domain.strip()] = url.strip()

    endpoints: dict[DomainType, str] = {}
    for domain_value, url in parsed.items():
        if not url:
            raise ValueError(f"Empty endpoint URL configured for domain '{domain_value}'.")
        endpoints[DomainType(domain_value)] = str(url)
    return endpoints
