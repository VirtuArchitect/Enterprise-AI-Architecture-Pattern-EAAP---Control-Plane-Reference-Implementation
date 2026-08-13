"""Repository for approval requests and decisions."""

from __future__ import annotations

import re
from typing import List, Optional

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from eaap_shared.enums import ExecutionState
from eaap_shared.logging import get_logger
from eaap_shared.models import ApprovalDecision, ApprovalRequest

logger = get_logger(__name__)


def _approval_from_payload(payload: object) -> ApprovalRequest:
    if isinstance(payload, str):
        return ApprovalRequest.model_validate_json(payload)
    return ApprovalRequest.model_validate(payload)


def _identity_matches(left: Optional[str], right: Optional[str]) -> bool:
    return bool(left and right and left.strip().casefold() == right.strip().casefold())


def _requester_for(approval: ApprovalRequest) -> Optional[str]:
    if approval.requester_id:
        return approval.requester_id
    match = re.search(r"Submitted by:\s*([^\n\r]+)", approval.summary)
    return match.group(1).strip() if match else None


class ApprovalRepository:

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_request(self, request: ApprovalRequest) -> None:
        await self._session.execute(
            text("""
                INSERT INTO approval_requests
                    (approval_id, correlation_id, tier, required_approvers,
                     state, expires_at, approved_by, change_request_id, full_request)
                VALUES
                    (:approval_id, :correlation_id, :tier, :required_approvers,
                     :state, :expires_at, :approved_by, :change_request_id,
                     CAST(:full_request AS jsonb))
            """),
            {
                "approval_id": request.approval_id,
                "correlation_id": request.correlation_id,
                "tier": request.tier.value,
                "required_approvers": request.required_approvers,
                "state": request.state.value,
                "expires_at": request.expires_at,
                "approved_by": request.approved_by,
                "change_request_id": request.change_request_id,
                "full_request": request.model_dump_json(),
            },
        )
        await self._session.commit()

    async def record_decision(
        self, approval_id: str, decision: ApprovalDecision
    ) -> ApprovalRequest:
        """Record an approver decision and return the updated request."""
        existing = await self.get_request(approval_id)
        if not existing:
            raise ValueError(f"Approval request '{approval_id}' not found")

        requester = _requester_for(existing)
        if _identity_matches(decision.decided_by, requester):
            raise ValueError(
                f"Requester '{decision.decided_by}' cannot decide their own request "
                f"'{approval_id}'. Separation of duties requires a different approver."
            )

        if decision.decision == ExecutionState.APPROVED:
            if decision.decided_by in existing.approved_by:
                raise ValueError(
                    f"Approver '{decision.decided_by}' has already approved request "
                    f"'{approval_id}'. Duplicate approvals do not count toward quorum."
                )

            updated_approvers = existing.approved_by + [decision.decided_by]
            new_state = (
                ExecutionState.APPROVED
                if len(updated_approvers) >= existing.required_approvers
                else ExecutionState.PENDING
            )
            updated_request = existing.model_copy(
                update={"approved_by": updated_approvers, "state": new_state}
            )
            await self._session.execute(
                text("""
                    UPDATE approval_requests
                    SET approved_by = :approvers, state = :state,
                        full_request = CAST(:full_request AS jsonb)
                    WHERE approval_id = :id
                """),
                {
                    "approvers": updated_approvers,
                    "state": new_state.value,
                    "full_request": updated_request.model_dump_json(),
                    "id": approval_id,
                },
            )
        else:
            updated_request = existing.model_copy(
                update={
                    "state": ExecutionState.REJECTED,
                    "rejected_by": decision.decided_by,
                    "rejection_reason": decision.notes,
                }
            )
            await self._session.execute(
                text("""
                    UPDATE approval_requests
                    SET state = 'REJECTED', rejected_by = :rejected_by,
                        rejection_reason = :reason,
                        full_request = CAST(:full_request AS jsonb)
                    WHERE approval_id = :id
                """),
                {
                    "rejected_by": decision.decided_by,
                    "reason": decision.notes,
                    "full_request": updated_request.model_dump_json(),
                    "id": approval_id,
                },
            )
        await self._session.commit()
        return await self.get_request(approval_id)

    async def get_request(self, approval_id: str) -> Optional[ApprovalRequest]:
        result = await self._session.execute(
            text("SELECT full_request FROM approval_requests WHERE approval_id = :id"),
            {"id": approval_id},
        )
        row = result.fetchone()
        if not row:
            return None
        return _approval_from_payload(row[0])

    async def get_tenant_for_request(self, approval_id: str) -> Optional[str]:
        result = await self._session.execute(
            text("""
                SELECT r.tenant_id
                FROM approval_requests a
                JOIN orchestration_requests r ON a.correlation_id = r.correlation_id
                WHERE a.approval_id = :id
            """),
            {"id": approval_id},
        )
        row = result.fetchone()
        return row[0] if row else None

    async def get_pending_by_tenant(
        self, tenant_id: str, tier: Optional[str] = None
    ) -> List[ApprovalRequest]:
        query = """
            SELECT a.full_request FROM approval_requests a
            JOIN orchestration_requests r ON a.correlation_id = r.correlation_id
            WHERE r.tenant_id = :tenant_id AND a.state = 'PENDING'
              AND a.expires_at > NOW()
        """
        params: dict = {"tenant_id": tenant_id}
        if tier:
            query += " AND a.tier = :tier"
            params["tier"] = tier
        query += " ORDER BY a.created_at ASC"
        result = await self._session.execute(text(query), params)
        return [_approval_from_payload(row[0]) for row in result.fetchall()]

    async def get_pending(self, tier: Optional[str] = None) -> List[ApprovalRequest]:
        query = """
            SELECT full_request FROM approval_requests
            WHERE state = 'PENDING'
              AND expires_at > NOW()
        """
        params: dict = {}
        if tier:
            query += " AND tier = :tier"
            params["tier"] = tier
        query += " ORDER BY created_at ASC"
        result = await self._session.execute(text(query), params)
        return [_approval_from_payload(row[0]) for row in result.fetchall()]
