"""Tests for orchestrator integration with the real domain-agent registry."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT / "shared" / "src"))
sys.path.insert(0, str(ROOT / "governance" / "src"))
sys.path.insert(0, str(ROOT / "agents" / "src"))
sys.path.insert(0, str(ROOT / "orchestrator" / "src"))

from eaap_agents.registry import AgentRegistry  # noqa: E402
from eaap_orchestrator.pipelines.orchestration_pipeline import OrchestrationPipeline  # noqa: E402
from eaap_shared.enums import ApprovalTier, DomainType, GovernanceVerdict  # noqa: E402
from eaap_shared.models import GovernanceDecision, OrchestrationRequest  # noqa: E402


class FailingApprovalClient:
    async def persist_approval_request(self, *args, **kwargs):
        raise AssertionError("Blocked requests must not be persisted for approval")


class BlockingGovernanceClient:
    async def evaluate(self, request, recommendations, conflicts):
        return GovernanceDecision(
            correlation_id=request.correlation_id,
            verdict=GovernanceVerdict.BLOCK,
            aggregate_confidence=0.9,
            confidence_threshold_met=True,
            required_approval_tier=ApprovalTier.TIER_2,
            rationale="Synthetic block for regression coverage.",
        )


@pytest.mark.asyncio
async def test_pipeline_uses_registered_domain_agent_instead_of_stub() -> None:
    pipeline = OrchestrationPipeline(domain_registry=AgentRegistry())
    request = OrchestrationRequest(
        submitted_by="operator@enterprise.com",
        tenant_id="tenant-test-001",
        intent="Assess Nutanix cluster health before adding a node",
        requested_domains=[DomainType.NUTANIX],
    )

    response = await pipeline.execute(request)

    assert response.domain_recommendations
    recommendation = response.domain_recommendations[0]
    assert recommendation.domain == DomainType.NUTANIX
    assert "[STUB]" not in recommendation.recommendation
    assert recommendation.evidence.items


@pytest.mark.asyncio
async def test_blocked_pipeline_does_not_persist_approval() -> None:
    pipeline = OrchestrationPipeline(
        domain_registry=AgentRegistry(),
        governance_client=BlockingGovernanceClient(),
        approval_client=FailingApprovalClient(),
    )
    request = OrchestrationRequest(
        submitted_by="operator@enterprise.com",
        tenant_id="tenant-test-001",
        intent="Assess Nutanix cluster health before adding a node",
        requested_domains=[DomainType.NUTANIX],
    )

    response = await pipeline.execute(request)

    assert response.decision.value.startswith("BLOCK")
    assert response.summary_for_approver is None
