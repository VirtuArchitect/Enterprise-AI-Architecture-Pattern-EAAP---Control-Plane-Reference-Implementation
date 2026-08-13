"""ITSM / CAB Integration - ServiceNow and Jira Service Desk connectors.

Enables bi-directional integration with enterprise ITSM systems:
- Push EAAP governance decisions to change requests
- Pull change request approval status into EAAP approval workflow
- Update change request with execution outcomes

Supports air-gapped environments via local ITSM proxy.
"""

from __future__ import annotations

import asyncio
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from eaap_shared.logging import get_logger
from eaap_shared.models import OrchestrationResponse
from eaap_shared.secrets import resolve_secret

logger = get_logger(__name__)


class ITSMConnector(ABC):
    """Abstract ITSM connector interface."""

    @abstractmethod
    async def push_governance_decision(
        self,
        change_request_id: str,
        response: OrchestrationResponse,
    ) -> bool:
        """Push EAAP governance decision to a change request."""

    @abstractmethod
    async def get_change_request_state(self, change_request_id: str) -> Dict[str, Any]:
        """Get the current state of a change request."""

    @abstractmethod
    async def update_change_request(
        self,
        change_request_id: str,
        updates: Dict[str, Any],
    ) -> bool:
        """Update a change request with execution outcomes."""


class ServiceNowConnector(ITSMConnector):
    """ServiceNow ITSM connector.

    Integrates with ServiceNow Change Management module via REST API.
    Compatible with ServiceNow Tokyo release and later.
    """

    def __init__(self) -> None:
        self._base_url = os.getenv("SERVICENOW_URL", "")
        self._username = os.getenv("SERVICENOW_USERNAME", "")
        self._password = resolve_secret("SERVICENOW_PASSWORD", "") or ""

    async def push_governance_decision(
        self,
        change_request_id: str,
        response: OrchestrationResponse,
    ) -> bool:
        if not self._base_url:
            logger.warning("ServiceNow URL not configured")
            return False
        try:
            import httpx

            payload = {
                "work_notes": self._build_work_notes(response),
                "u_eaap_correlation_id": response.correlation_id,
                "u_eaap_governance_verdict": response.governance.verdict.value,
                "u_eaap_confidence": str(response.aggregate_confidence),
                "u_eaap_approval_tier": response.required_approval_tier.value,
            }
            async with httpx.AsyncClient() as client:
                resp = await self._patch_with_retries(
                    client,
                    f"{self._base_url}/api/now/table/change_request/{change_request_id}",
                    payload,
                )
                resp.raise_for_status()
            logger.info(
                "ServiceNow change request updated",
                change_request_id=change_request_id,
                verdict=response.governance.verdict.value,
            )
            return True
        except Exception as exc:
            logger.error("ServiceNow update failed", exc_info=exc)
            return False

    async def get_change_request_state(self, change_request_id: str) -> Dict[str, Any]:
        if not self._base_url:
            return {}
        try:
            import httpx

            async with httpx.AsyncClient() as client:
                resp = await client.get(
                    f"{self._base_url}/api/now/table/change_request/{change_request_id}",
                    params={"sysparm_fields": "number,state,approval,short_description"},
                    auth=(self._username, self._password),
                    timeout=30,
                )
                resp.raise_for_status()
                return resp.json().get("result", {})
        except Exception as exc:
            logger.error("ServiceNow read failed", exc_info=exc)
            return {}

    async def update_change_request(self, change_request_id: str, updates: Dict[str, Any]) -> bool:
        if not self._base_url:
            return False
        try:
            import httpx

            async with httpx.AsyncClient() as client:
                resp = await self._patch_with_retries(
                    client,
                    f"{self._base_url}/api/now/table/change_request/{change_request_id}",
                    updates,
                )
                resp.raise_for_status()
            return True
        except Exception as exc:
            logger.error("ServiceNow update failed", exc_info=exc)
            return False

    async def _patch_with_retries(
        self,
        client: Any,
        url: str,
        payload: Dict[str, Any],
    ) -> Any:
        last_error: Exception | None = None
        for attempt in range(3):
            try:
                response = await client.patch(
                    url,
                    json=payload,
                    auth=(self._username, self._password),
                    timeout=30,
                )
                if response.status_code < 500:
                    return response
                last_error = RuntimeError(
                    f"ServiceNow transient status {response.status_code}"
                )
            except Exception as exc:
                last_error = exc

            if attempt < 2:
                await asyncio.sleep(0.3 * (attempt + 1))

        assert last_error is not None
        raise last_error

    def _build_work_notes(self, response: OrchestrationResponse) -> str:
        rules_passed = [
            e.rule.value for e in response.governance.rule_evaluations if e.result.value == "PASS"
        ]
        rules_failed = [r.value for r in response.governance.blocking_rules]
        return (
            f"EAAP Control Plane - Governance Assessment\n"
            f"Correlation ID: {response.correlation_id}\n"
            f"Verdict: {response.governance.verdict.value}\n"
            f"Confidence: {response.aggregate_confidence:.3f}\n"
            f"Approval Tier: {response.required_approval_tier.value}\n"
            f"Rules Passed: {', '.join(rules_passed)}\n"
            + (f"Rules Failed: {', '.join(rules_failed)}\n" if rules_failed else "")
            + f"Recommendation (excerpt): {response.recommendation[:500]}"
        )


class JiraServiceDeskConnector(ITSMConnector):
    """Jira Service Management connector."""

    def __init__(self) -> None:
        self._base_url = os.getenv("JIRA_URL", "")
        self._api_token = resolve_secret("JIRA_API_TOKEN", "") or ""
        self._user_email = os.getenv("JIRA_USER_EMAIL", "")

    async def push_governance_decision(
        self, change_request_id: str, response: OrchestrationResponse
    ) -> bool:
        if not self._base_url:
            return False
        try:
            import base64

            import httpx

            auth = base64.b64encode(f"{self._user_email}:{self._api_token}".encode()).decode()
            comment = {
                "body": {
                    "type": "doc",
                    "version": 1,
                    "content": [
                        {
                            "type": "paragraph",
                            "content": [
                                {
                                    "type": "text",
                                    "text": (
                                        f"EAAP Governance: {response.governance.verdict.value} | "
                                        f"Confidence: {response.aggregate_confidence:.3f} | "
                                        f"Tier: {response.required_approval_tier.value} | "
                                        f"Correlation: {response.correlation_id}"
                                    ),
                                }
                            ],
                        }
                    ],
                }
            }
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self._base_url}/rest/api/3/issue/{change_request_id}/comment",
                    json=comment,
                    headers={"Authorization": f"Basic {auth}", "Content-Type": "application/json"},
                    timeout=30,
                )
                resp.raise_for_status()
            return True
        except Exception as exc:
            logger.error("Jira update failed", exc_info=exc)
            return False

    async def get_change_request_state(self, change_request_id: str) -> Dict[str, Any]:
        return {}  # Phase 4: implement full Jira issue read

    async def update_change_request(self, change_request_id: str, updates: Dict[str, Any]) -> bool:
        return False  # Phase 4: implement Jira issue update


def get_itsm_connector() -> Optional[ITSMConnector]:
    """Factory: return configured ITSM connector or None."""
    provider = os.getenv("ITSM_PROVIDER", "").lower()
    if provider == "servicenow":
        return ServiceNowConnector()
    if provider in ("jira", "jsm"):
        return JiraServiceDeskConnector()
    logger.info("No ITSM provider configured - CAB integration disabled")
    return None
