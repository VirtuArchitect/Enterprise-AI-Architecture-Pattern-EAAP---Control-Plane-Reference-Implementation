"""Tests for approval-complete execution token issuance."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_approval.workflow import ApprovalWorkflowEngine
from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass, ExecutionState
from eaap_shared.models import (
    ApprovalDecision,
    DomainRecommendation,
    EvidenceBundle,
    EvidenceItem,
    GovernanceDecision,
    OrchestrationDecision,
    OrchestrationRequest,
    OrchestrationResponse,
)


def make_request() -> OrchestrationRequest:
    return OrchestrationRequest(
        correlation_id="test-correlation-approval",
        submitted_by="operator@enterprise.com",
        tenant_id="tenant-test-001",
        intent="Validate Nutanix cluster expansion readiness",
        context={"allowed_actions": ["validate"]},
    )


def make_response(request: OrchestrationRequest) -> OrchestrationResponse:
    evidence = EvidenceBundle(
        domain=DomainType.NUTANIX,
        items=[
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="test",
                claim="cluster expansion validation requires approval",
                confidence_contribution=0.9,
            )
        ],
        aggregate_confidence=0.9,
        lowest_class=EvidenceClass.VENDOR_SUPPORTED,
    )
    recommendation = DomainRecommendation(
        domain=DomainType.NUTANIX,
        correlation_id=request.correlation_id,
        recommendation="Validate cluster expansion readiness",
        rationale="Controlled validation before execution",
        confidence_score=0.9,
        evidence=evidence,
        required_approval_tier=ApprovalTier.TIER_1,
        blast_radius=BlastRadius.LOCAL,
        preconditions=["cluster-01"],
        rollback_steps=["restore previous cluster readiness state"],
    )
    governance = GovernanceDecision(
        correlation_id=request.correlation_id,
        verdict="ESCALATE",
        aggregate_confidence=0.9,
        confidence_threshold_met=True,
        required_approval_tier=ApprovalTier.TIER_1,
        rationale="Human approval required.",
    )
    return OrchestrationResponse(
        correlation_id=request.correlation_id,
        request_id=request.request_id,
        decision=OrchestrationDecision.PROCEED_WITH_APPROVAL,
        governance=governance,
        recommendation="Approval required",
        rationale="Approval required",
        domain_recommendations=[recommendation],
        conflicts_resolved=True,
        aggregate_confidence=0.9,
        required_approval_tier=ApprovalTier.TIER_1,
    )


@pytest.mark.asyncio
async def test_approved_request_issues_scoped_execution_token() -> None:
    engine = ApprovalWorkflowEngine()
    request = make_request()
    response = make_response(request)
    approval = engine.create_approval_request(response, request)
    assert approval is not None

    approval = engine.process_decision(
        approval.approval_id,
        ApprovalDecision(
            approval_id=approval.approval_id,
            decided_by="approver@enterprise.com",
            decision=ExecutionState.APPROVED,
        ),
    )
    token, rollback_plan = await engine.issue_execution_token_after_approval(
        approval, response, request
    )

    assert token.authorized_actor == request.submitted_by
    assert token.tenant_id == request.tenant_id
    assert token.allowed_actions == ["validate"]
    assert token.issued_for_approval_id == approval.approval_id
    assert token.rollback_plan_id == rollback_plan.plan_id
    assert rollback_plan.target_resources == ["cluster-01"]


@pytest.mark.asyncio
async def test_pending_approval_cannot_issue_execution_token() -> None:
    engine = ApprovalWorkflowEngine()
    request = make_request()
    response = make_response(request)
    approval = engine.create_approval_request(response, request)
    assert approval is not None

    with pytest.raises(ValueError, match="not fully approved"):
        await engine.issue_execution_token_after_approval(approval, response, request)


def test_same_approver_cannot_count_twice() -> None:
    engine = ApprovalWorkflowEngine()
    request = make_request()
    response = make_response(request)
    response.required_approval_tier = ApprovalTier.TIER_2
    approval = engine.create_approval_request(response, request)
    assert approval is not None

    decision = ApprovalDecision(
        approval_id=approval.approval_id,
        decided_by="approver@enterprise.com",
        decision=ExecutionState.APPROVED,
    )
    engine.process_decision(approval.approval_id, decision)

    with pytest.raises(ValueError, match="already approved"):
        engine.process_decision(approval.approval_id, decision)
