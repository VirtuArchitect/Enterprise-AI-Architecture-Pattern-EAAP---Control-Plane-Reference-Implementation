"""Approval Workflow Engine - routes requests to the correct approval tier.

Implements the tiered human approval model (T0–T3) from EAAP-ARCH-003:
  T0: Automated, no approval needed
  T1: Single approver, 24h window
  T2: Dual approver (different teams), 48h window
  T3: Senior leadership / CAB, 72h window, CAB review required

Stale approvals are automatically expired.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from eaap_shared.enums import ApprovalTier, ExecutionState
from eaap_shared.logging import get_logger
from eaap_shared.models import (
    ApprovalDecision,
    ApprovalRequest,
    ExecutionToken,
    OrchestrationRequest,
    OrchestrationResponse,
    RollbackPlan,
)

logger = get_logger(__name__)

# In-memory store for Phase 2 (replaced by ApprovalRepository in production)
_pending_approvals: dict[str, ApprovalRequest] = {}


TIER_EXPIRY_HOURS = {
    ApprovalTier.TIER_0: 0,
    ApprovalTier.TIER_1: 24,
    ApprovalTier.TIER_2: 48,
    ApprovalTier.TIER_3: 72,
}

TIER_REQUIRED_APPROVERS = {
    ApprovalTier.TIER_0: 0,
    ApprovalTier.TIER_1: 1,
    ApprovalTier.TIER_2: 2,
    ApprovalTier.TIER_3: 3,
}


class ApprovalWorkflowEngine:
    """Routes orchestration responses to the appropriate approval tier."""

    def __init__(self, repository: Optional[object] = None, token_repository: Optional[object] = None) -> None:
        self._repository = repository
        self._token_repository = token_repository

    async def persist_approval_request(
        self,
        approval: ApprovalRequest,
        request: OrchestrationRequest,
        response_context: Optional[OrchestrationResponse] = None,
    ) -> ApprovalRequest:
        """Persist an already-built approval request.

        The orchestrator uses this hook when it builds the approval request as part
        of the governed response. In local/dev mode the in-memory store remains the
        fallback, while production wiring can inject ApprovalRepository.
        """
        _pending_approvals[approval.approval_id] = approval
        approval = approval.model_copy(
            update={
                "orchestration_request": request,
                "orchestration_response": response_context,
            }
        )
        _pending_approvals[approval.approval_id] = approval
        if self._repository:
            await self._repository.save_request(approval)
        logger.info(
            "Approval request persisted",
            approval_id=approval.approval_id,
            tier=approval.tier.value,
            correlation_id=request.correlation_id,
            persisted=bool(self._repository),
        )
        return approval

    def create_approval_request(
        self,
        response: OrchestrationResponse,
        request: OrchestrationRequest,
    ) -> Optional[ApprovalRequest]:
        """Create an approval request for non-T0 responses.

        Returns None for T0 (automated) responses.
        """
        tier = response.required_approval_tier
        if tier == ApprovalTier.TIER_0:
            logger.info(
                "T0 path: no approval required",
                correlation_id=request.correlation_id,
            )
            return None

        hours = TIER_EXPIRY_HOURS[tier]
        required = TIER_REQUIRED_APPROVERS[tier]
        now = datetime.now(timezone.utc)

        approval = ApprovalRequest(
            correlation_id=request.correlation_id,
            expires_at=now + timedelta(hours=hours),
            tier=tier,
            required_approvers=required,
            summary=self._build_summary(response, request),
            recommendation_ids=[r.recommendation_id for r in response.domain_recommendations],
            governance_decision_id=response.governance.decision_id,
            change_request_id=request.change_request_id,
            orchestration_request=request,
            orchestration_response=response,
        )

        _pending_approvals[approval.approval_id] = approval
        logger.info(
            "Approval request created",
            approval_id=approval.approval_id,
            tier=tier.value,
            required_approvers=required,
            expires_at=approval.expires_at.isoformat(),
            correlation_id=request.correlation_id,
        )
        return approval

    async def create_approval_request_async(
        self,
        response: OrchestrationResponse,
        request: OrchestrationRequest,
    ) -> Optional[ApprovalRequest]:
        approval = self.create_approval_request(response, request)
        if approval and self._repository:
            await self._repository.save_request(approval)
        return approval

    async def get_approval_request(self, approval_id: str) -> Optional[ApprovalRequest]:
        if self._repository:
            return await self._repository.get_request(approval_id)
        return _pending_approvals.get(approval_id)

    async def list_pending_approvals(
        self, tier: Optional[ApprovalTier] = None
    ) -> List[ApprovalRequest]:
        if self._repository:
            return await self._repository.get_pending(tier.value if tier else None)
        return self.get_pending_approvals(tier)

    async def process_decision_async(
        self,
        approval_id: str,
        decision: ApprovalDecision,
    ) -> ApprovalRequest:
        if self._repository:
            return await self._repository.record_decision(approval_id, decision)
        return self.process_decision(approval_id, decision)

    async def expire_stale_async(self) -> int:
        if self._repository:
            return await self._repository.expire_stale()
        return self.expire_stale()

    async def issue_execution_token_for_approval_id(
        self,
        approval_id: str,
    ) -> tuple[ExecutionToken, RollbackPlan]:
        approval = await self.get_approval_request(approval_id)
        if not approval:
            raise ValueError(f"Approval request '{approval_id}' not found")
        if not approval.orchestration_response or not approval.orchestration_request:
            raise ValueError(
                f"Approval request '{approval_id}' is missing its bound orchestration context."
            )
        return await self.issue_execution_token_after_approval(
            approval,
            approval.orchestration_response,
            approval.orchestration_request,
        )

    async def issue_execution_token_after_approval(
        self,
        approval: ApprovalRequest,
        response: OrchestrationResponse,
        request: OrchestrationRequest,
    ) -> tuple[ExecutionToken, RollbackPlan]:
        """Issue an execution token only after the required approval is complete."""
        if not self.is_fully_approved(approval):
            raise ValueError(
                f"Approval request '{approval.approval_id}' is not fully approved."
            )
        if not response.domain_recommendations:
            raise ValueError("Cannot issue execution token without domain recommendations.")

        primary = response.domain_recommendations[0]
        if not primary.rollback_steps:
            raise ValueError("Cannot issue execution token without rollback steps.")

        rollback_plan = RollbackPlan(
            correlation_id=request.correlation_id,
            created_by=request.submitted_by,
            target_domain=primary.domain,
            target_resources=primary.preconditions,
            rollback_steps=primary.rollback_steps,
        )
        token = ExecutionToken(
            correlation_id=request.correlation_id,
            tenant_id=request.tenant_id,
            authorized_actor=request.submitted_by,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
            state=ExecutionState.APPROVED,
            approved_by=approval.approved_by,
            required_approvers=approval.required_approvers,
            allowed_actions=list(request.context.get("allowed_actions", ["read", "validate", "report"])),
            target_domain=primary.domain,
            target_resources=primary.preconditions,
            blast_radius=primary.blast_radius,
            rollback_plan_id=rollback_plan.plan_id,
            issued_for_approval_id=approval.approval_id,
        )

        if self._token_repository:
            await self._token_repository.save_rollback_plan(rollback_plan)
            await self._token_repository.save_token(token)
        logger.info(
            "Execution token issued after approval",
            approval_id=approval.approval_id,
            token_id=token.token_id,
            correlation_id=request.correlation_id,
            persisted=bool(self._token_repository),
        )
        return token, rollback_plan

    def process_decision(
        self,
        approval_id: str,
        decision: ApprovalDecision,
    ) -> ApprovalRequest:
        """Process an approver decision and update request state."""
        approval = _pending_approvals.get(approval_id)
        if not approval:
            raise ValueError(f"Approval request '{approval_id}' not found")

        now = datetime.now(timezone.utc)
        if now > approval.expires_at:
            approval = approval.model_copy(update={"state": ExecutionState.EXPIRED})
            _pending_approvals[approval_id] = approval
            raise ValueError(
                f"Approval request '{approval_id}' has expired (expired {approval.expires_at.isoformat()}). "
                "A new orchestration request is required."
            )

        if decision.decision == ExecutionState.APPROVED:
            if decision.decided_by in approval.approved_by:
                raise ValueError(
                    f"Approver '{decision.decided_by}' has already approved request '{approval_id}'"
                )
            updated_approvers = approval.approved_by + [decision.decided_by]
            new_state = (
                ExecutionState.APPROVED
                if len(updated_approvers) >= approval.required_approvers
                else ExecutionState.PENDING
            )
            approval = approval.model_copy(update={
                "approved_by": updated_approvers,
                "state": new_state,
            })
        elif decision.decision == ExecutionState.REJECTED:
            approval = approval.model_copy(update={
                "state": ExecutionState.REJECTED,
                "rejected_by": decision.decided_by,
                "rejection_reason": decision.notes,
            })
        else:
            raise ValueError(f"Invalid decision state: {decision.decision}")

        _pending_approvals[approval_id] = approval
        logger.info(
            "Approval decision recorded",
            approval_id=approval_id,
            decided_by=decision.decided_by,
            decision=decision.decision.value,
            new_state=approval.state.value,
            approvers_so_far=len(approval.approved_by),
            required=approval.required_approvers,
        )
        return approval

    def is_fully_approved(self, approval: ApprovalRequest) -> bool:
        return (
            approval.state == ExecutionState.APPROVED
            and len(approval.approved_by) >= approval.required_approvers
            and datetime.now(timezone.utc) <= approval.expires_at
        )

    def get_pending_approvals(
        self, tier: Optional[ApprovalTier] = None
    ) -> List[ApprovalRequest]:
        now = datetime.now(timezone.utc)
        result = [
            a for a in _pending_approvals.values()
            if a.state == ExecutionState.PENDING and a.expires_at > now
        ]
        if tier:
            result = [a for a in result if a.tier == tier]
        return sorted(result, key=lambda a: a.created_at)

    def expire_stale(self) -> int:
        """Expire all overdue pending approvals. Returns count expired."""
        now = datetime.now(timezone.utc)
        count = 0
        for approval_id, approval in _pending_approvals.items():
            if approval.state == ExecutionState.PENDING and approval.expires_at <= now:
                _pending_approvals[approval_id] = approval.model_copy(
                    update={"state": ExecutionState.EXPIRED}
                )
                count += 1
                logger.info("Approval expired", approval_id=approval_id, tier=approval.tier.value)
        return count

    def _build_summary(
        self, response: OrchestrationResponse, request: OrchestrationRequest
    ) -> str:
        domains = ", ".join(r.domain.value for r in response.domain_recommendations)
        return (
            f"EAAP Approval Required ({response.required_approval_tier.value})\n"
            f"Submitted by: {request.submitted_by}\n"
            f"Intent: {request.intent[:200]}\n"
            f"Domains assessed: {domains}\n"
            f"Aggregate confidence: {response.aggregate_confidence:.3f}\n"
            f"Governance verdict: {response.governance.verdict.value}\n"
            f"Change Request: {request.change_request_id or 'N/A'}\n"
            f"Correlation ID: {request.correlation_id}"
        )
