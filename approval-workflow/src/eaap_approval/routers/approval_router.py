"""Approval Workflow API routes."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Header, HTTPException, Query, status

from eaap_shared.enums import ApprovalTier, ExecutionState
from eaap_shared.logging import get_logger
from eaap_shared.models import ApprovalDecision, ApprovalRequest, OrchestrationResponse, OrchestrationRequest

from ..workflow import ApprovalWorkflowEngine

router = APIRouter()
logger = get_logger(__name__)
_engine = ApprovalWorkflowEngine()


@router.post(
    "/",
    response_model=Optional[ApprovalRequest],
    summary="Create an approval request from an orchestration response",
    status_code=status.HTTP_201_CREATED,
)
async def create_approval(
    response: OrchestrationResponse,
    request: OrchestrationRequest,
) -> Optional[ApprovalRequest]:
    approval = _engine.create_approval_request(response, request)
    return approval


@router.get(
    "/",
    response_model=List[ApprovalRequest],
    summary="List pending approvals",
)
async def list_pending(
    tier: Optional[ApprovalTier] = Query(None),
) -> List[ApprovalRequest]:
    return _engine.get_pending_approvals(tier)


@router.post(
    "/{approval_id}/decide",
    response_model=ApprovalRequest,
    summary="Submit an approval decision",
)
async def decide(
    approval_id: str,
    decision: ApprovalDecision,
) -> ApprovalRequest:
    try:
        updated = _engine.process_decision(approval_id, decision)
        return updated
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get(
    "/{approval_id}",
    response_model=ApprovalRequest,
    summary="Get an approval request by ID",
)
async def get_approval(approval_id: str) -> ApprovalRequest:
    from ..workflow import _pending_approvals
    approval = _pending_approvals.get(approval_id)
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Approval request '{approval_id}' not found",
        )
    return approval


@router.post(
    "/admin/expire-stale",
    summary="Expire all stale pending approvals (scheduled maintenance)",
)
async def expire_stale() -> dict:
    count = _engine.expire_stale()
    return {"expired_count": count}
