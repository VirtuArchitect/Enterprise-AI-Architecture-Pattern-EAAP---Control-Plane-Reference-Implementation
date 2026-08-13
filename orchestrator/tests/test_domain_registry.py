"""Tests for the real domain agent registry integration."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_orchestrator.domain_registry import (  # noqa: E402
    DomainAgentRegistryError,
    HttpDomainAgentRegistry,
    _parse_endpoint_mapping,
)
from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass  # noqa: E402
from eaap_shared.models import (  # noqa: E402
    DomainRecommendation,
    EvidenceBundle,
    EvidenceItem,
    OrchestrationRequest,
)


def make_request() -> OrchestrationRequest:
    return OrchestrationRequest(
        correlation_id="corr-domain-registry-test",
        submitted_by="operator@enterprise.com",
        tenant_id="tenant-test-001",
        intent="Assess a VMware restore on NetApp storage",
        requested_domains=[DomainType.VMWARE, DomainType.NETAPP],
        context={"accountability_d2_owner": "platform-ops"},
    )


def make_recommendation(domain: DomainType, correlation_id: str) -> DomainRecommendation:
    evidence = EvidenceBundle(
        domain=domain,
        items=[
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source=f"{domain.value}-agent",
                claim=f"{domain.value} agent assessed the request",
                confidence_contribution=0.82,
            )
        ],
        aggregate_confidence=0.82,
        lowest_class=EvidenceClass.BEST_PRACTICE,
    )
    return DomainRecommendation(
        domain=domain,
        correlation_id=correlation_id,
        recommendation=f"{domain.value} recommendation",
        rationale=f"{domain.value} rationale",
        confidence_score=0.82,
        evidence=evidence,
        required_approval_tier=ApprovalTier.TIER_1,
        blast_radius=BlastRadius.LOCAL,
        rollback_steps=[f"Rollback {domain.value} change"],
    )


class TestHttpDomainAgentRegistry:

    def test_delegates_to_all_requested_agent_endpoints(self, monkeypatch):
        request = make_request()
        calls: list[tuple[str, dict, dict]] = []

        class FakeBus:
            async def publish(self, subject, payload):
                return None

        async def fake_get_bus():
            return FakeBus()

        monkeypatch.setattr("eaap_orchestrator.domain_registry.get_bus", fake_get_bus)

        def sync_handler(http_request: httpx.Request) -> httpx.Response:
            body = http_request.read()
            payload = httpx.Response(200, content=body).json()
            domain = DomainType(payload["domain"])
            calls.append((str(http_request.url), dict(http_request.headers), payload))
            recommendation = make_recommendation(domain, request.correlation_id)
            return httpx.Response(
                200,
                json={"recommendation": recommendation.model_dump(mode="json")},
            )

        registry = HttpDomainAgentRegistry(
            {
                DomainType.VMWARE: "http://vmware-agent/recommend",
                DomainType.NETAPP: "http://netapp-agent/recommend",
            },
            transport=httpx.MockTransport(sync_handler),
        )

        recommendations = asyncio.run(
            registry.delegate(request, [DomainType.VMWARE, DomainType.NETAPP])
        )

        assert [r.domain for r in recommendations] == [DomainType.VMWARE, DomainType.NETAPP]
        assert {call[2]["domain"] for call in calls} == {"vmware", "netapp"}
        assert all(
            call[1]["x-correlation-id"] == request.correlation_id for call in calls
        )
        assert all(call[2]["request"]["tenant_id"] == request.tenant_id for call in calls)

    def test_fails_closed_when_requested_domain_has_no_endpoint(self):
        request = make_request()
        registry = HttpDomainAgentRegistry(
            {DomainType.VMWARE: "http://vmware-agent/recommend"}
        )

        with pytest.raises(DomainAgentRegistryError, match="netapp"):
            asyncio.run(registry.delegate(request, [DomainType.VMWARE, DomainType.NETAPP]))

    def test_parses_csv_endpoint_mapping(self):
        endpoints = _parse_endpoint_mapping(
            "vmware=http://vmware-agent/recommend,netapp=http://netapp-agent/recommend"
        )

        assert endpoints == {
            DomainType.VMWARE: "http://vmware-agent/recommend",
            DomainType.NETAPP: "http://netapp-agent/recommend",
        }
