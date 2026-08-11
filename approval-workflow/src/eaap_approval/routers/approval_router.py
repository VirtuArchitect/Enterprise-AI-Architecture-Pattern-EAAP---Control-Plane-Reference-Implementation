"""Approval Workflow API routes."""

from __future__ import annotations

from typing import List, Optional

from eaap_shared.db.engine import get_session_dep
from eaap_shared.db.repositories.approval_repository import ApprovalRepository
from eaap_shared.db.repositories.token_repository import TokenRepository
from eaap_shared.enums import ApprovalTier
from eaap_shared.logging import get_logger
from eaap_shared.models import (
    ApprovalDecision,
    ApprovalRequest,
    ExecutionToken,
    OrchestrationRequest,
    OrchestrationResponse,
    RollbackPlan,
)
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..workflow import ApprovalWorkflowEngine

router = APIRouter()
logger = get_logger(__name__)
_engine = ApprovalWorkflowEngine()


class CreateApprovalPayload(BaseModel):
    response: OrchestrationResponse
    request: OrchestrationRequest


class PersistApprovalPayload(BaseModel):
    approval: ApprovalRequest
    request: OrchestrationRequest
    response: Optional[OrchestrationResponse] = None


class IssueExecutionTokenResponse(BaseModel):
    token: ExecutionToken
    rollback_plan: RollbackPlan


def _db_engine(session: AsyncSession) -> ApprovalWorkflowEngine:
    return ApprovalWorkflowEngine(
        repository=ApprovalRepository(session),
        token_repository=TokenRepository(session),
    )


@router.post(
    "/",
    response_model=Optional[ApprovalRequest],
    summary="Create an approval request from an orchestration response",
    status_code=status.HTTP_201_CREATED,
)
async def create_approval(
    payload: CreateApprovalPayload,
    session: AsyncSession = Depends(get_session_dep),
) -> Optional[ApprovalRequest]:
    return await _db_engine(session).create_approval_request_async(payload.response, payload.request)


@router.post(
    "/persist",
    response_model=ApprovalRequest,
    summary="Persist an approval request already created by the orchestrator",
    status_code=status.HTTP_201_CREATED,
)
async def persist_approval(
    payload: PersistApprovalPayload,
    session: AsyncSession = Depends(get_session_dep),
) -> ApprovalRequest:
    return await _db_engine(session).persist_approval_request(
        payload.approval,
        payload.request,
        payload.response,
    )


@router.get(
    "/",
    response_model=List[ApprovalRequest],
    summary="List pending approvals",
)
async def list_pending(
    tier: Optional[ApprovalTier] = Query(None),
    session: AsyncSession = Depends(get_session_dep),
) -> List[ApprovalRequest]:
    return await _db_engine(session).list_pending_approvals(tier)


@router.post(
    "/{approval_id}/decide",
    response_model=ApprovalRequest,
    summary="Submit an approval decision",
)
async def decide(
    approval_id: str,
    decision: ApprovalDecision,
    session: AsyncSession = Depends(get_session_dep),
) -> ApprovalRequest:
    try:
        updated = await _db_engine(session).process_decision_async(approval_id, decision)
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
async def get_approval(
    approval_id: str,
    session: AsyncSession = Depends(get_session_dep),
) -> ApprovalRequest:
    approval = await _db_engine(session).get_approval_request(approval_id)
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Approval request '{approval_id}' not found",
        )
    return approval


@router.post(
    "/{approval_id}/issue-execution-token",
    response_model=IssueExecutionTokenResponse,
    summary="Issue an execution token for a fully approved request",
)
async def issue_execution_token(
    approval_id: str,
    session: AsyncSession = Depends(get_session_dep),
) -> IssueExecutionTokenResponse:
    try:
        token, rollback_plan = await _db_engine(session).issue_execution_token_for_approval_id(
            approval_id
        )
        return IssueExecutionTokenResponse(token=token, rollback_plan=rollback_plan)
    except ValueError as exc:
        status_code = (
            status.HTTP_404_NOT_FOUND
            if "not found" in str(exc)
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.post(
    "/admin/expire-stale",
    summary="Expire all stale pending approvals (scheduled maintenance)",
)
async def expire_stale(
    session: AsyncSession = Depends(get_session_dep),
) -> dict:
    count = await _db_engine(session).expire_stale_async()
    return {"expired_count": count}
