"""Tests for approval quorum handling."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_approval.workflow import ApprovalWorkflowEngine, _pending_approvals
from eaap_shared.enums import ApprovalTier, ExecutionState
from eaap_shared.models import ApprovalDecision, ApprovalRequest


def make_approval(
    required_approvers: int = 2,
    requester_id: str | None = None,
    summary: str = "Approval test",
) -> ApprovalRequest:
    return ApprovalRequest(
        correlation_id="test-correlation-approval",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        tier=ApprovalTier.TIER_2,
        required_approvers=required_approvers,
        summary=summary,
        governance_decision_id="decision-001",
        requester_id=requester_id,
    )


class TestApprovalWorkflow:

    def setup_method(self):
        _pending_approvals.clear()
        self.engine = ApprovalWorkflowEngine()

    def test_duplicate_approver_does_not_satisfy_quorum(self):
        approval = make_approval(required_approvers=2)
        _pending_approvals[approval.approval_id] = approval

        first = ApprovalDecision(
            approval_id=approval.approval_id,
            decided_by="approver-a@enterprise.com",
            decision=ExecutionState.APPROVED,
        )
        updated = self.engine.process_decision(approval.approval_id, first)
        assert updated.state == ExecutionState.PENDING

        duplicate = ApprovalDecision(
            approval_id=approval.approval_id,
            decided_by="approver-a@enterprise.com",
            decision=ExecutionState.APPROVED,
        )
        with pytest.raises(ValueError, match="already approved"):
            self.engine.process_decision(approval.approval_id, duplicate)

        stored = _pending_approvals[approval.approval_id]
        assert stored.state == ExecutionState.PENDING
        assert stored.approved_by == ["approver-a@enterprise.com"]

    def test_distinct_approvers_satisfy_quorum(self):
        approval = make_approval(required_approvers=2)
        _pending_approvals[approval.approval_id] = approval

        for approver in ("approver-a@enterprise.com", "approver-b@enterprise.com"):
            decision = ApprovalDecision(
                approval_id=approval.approval_id,
                decided_by=approver,
                decision=ExecutionState.APPROVED,
            )
            updated = self.engine.process_decision(approval.approval_id, decision)

        assert updated.state == ExecutionState.APPROVED
        assert updated.approved_by == [
            "approver-a@enterprise.com",
            "approver-b@enterprise.com",
        ]

    def test_requester_cannot_approve_own_request(self):
        approval = make_approval(
            required_approvers=1,
            requester_id="requester@enterprise.com",
        )
        _pending_approvals[approval.approval_id] = approval

        decision = ApprovalDecision(
            approval_id=approval.approval_id,
            decided_by="requester@enterprise.com",
            decision=ExecutionState.APPROVED,
        )

        with pytest.raises(ValueError, match="cannot decide their own request"):
            self.engine.process_decision(approval.approval_id, decision)

        stored = _pending_approvals[approval.approval_id]
        assert stored.state == ExecutionState.PENDING
        assert stored.approved_by == []

    def test_requester_detection_falls_back_to_legacy_summary(self):
        approval = make_approval(
            required_approvers=1,
            summary="EAAP Approval Required (T1)\nSubmitted by: requester@enterprise.com\nIntent: test",
        )
        _pending_approvals[approval.approval_id] = approval

        decision = ApprovalDecision(
            approval_id=approval.approval_id,
            decided_by="REQUESTER@enterprise.com",
            decision=ExecutionState.APPROVED,
        )

        with pytest.raises(ValueError, match="cannot decide their own request"):
            self.engine.process_decision(approval.approval_id, decision)

    def test_requester_cannot_reject_own_request(self):
        approval = make_approval(
            required_approvers=1,
            requester_id="requester@enterprise.com",
        )
        _pending_approvals[approval.approval_id] = approval

        decision = ApprovalDecision(
            approval_id=approval.approval_id,
            decided_by="requester@enterprise.com",
            decision=ExecutionState.REJECTED,
            notes="Cancel this request",
        )

        with pytest.raises(ValueError, match="cannot decide their own request"):
            self.engine.process_decision(approval.approval_id, decision)

        stored = _pending_approvals[approval.approval_id]
        assert stored.state == ExecutionState.PENDING
        assert stored.rejected_by is None
