"""Approval Workflow API routes."""

from __future__ import annotations

from typing import List, Optional

from eaap_shared.auth import (
    TIER_PERMISSION,
    ActorContext,
    enforce_permission,
    enforce_tenant,
    require_any_permission,
    require_permission,
)
from eaap_shared.db.engine import get_session_dep
from eaap_shared.db.repositories.approval_repository import ApprovalRepository
from eaap_shared.enums import ApprovalTier
from eaap_shared.logging import get_logger
from eaap_shared.models import (
    ApprovalDecision,
    ApprovalRequest,
    OrchestrationRequest,
    OrchestrationResponse,
)
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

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
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("approval:request:create")),
) -> Optional[ApprovalRequest]:
    enforce_tenant(actor, request.tenant_id)
    approval = _engine.create_approval_request(response, request)
    if approval:
        await ApprovalRepository(session).save_request(approval)
    return approval


@router.get(
    "/",
    response_model=List[ApprovalRequest],
    summary="List pending approvals",
)
async def list_pending(
    tenant_id: Optional[str] = Query(None),
    tier: Optional[ApprovalTier] = Query(None),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("approval:request:read:all")),
) -> List[ApprovalRequest]:
    enforce_tenant(actor, tenant_id)
    if tenant_id:
        return await ApprovalRepository(session).get_pending_by_tenant(
            tenant_id=tenant_id,
            tier=tier.value if tier else None,
        )
    persisted = await ApprovalRepository(session).get_pending(tier.value if tier else None)
    return persisted or _engine.get_pending_approvals(tier)


@router.post(
    "/{approval_id}/decide",
    response_model=ApprovalRequest,
    summary="Submit an approval decision",
)
async def decide(
    approval_id: str,
    decision: ApprovalDecision,
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_any_permission(
        "approval:request:decide:tier1",
        "approval:request:decide:tier2",
        "approval:request:decide:tier3",
    )),
) -> ApprovalRequest:
    try:
        repo = ApprovalRepository(session)
        stored = await repo.get_request(approval_id)
        if stored:
            enforce_tenant(actor, await repo.get_tenant_for_request(approval_id))
            enforce_permission(actor, TIER_PERMISSION.get(stored.tier.value, "approval:request:decide:tier3"))
            if decision.decided_by != actor.subject:
                decision = decision.model_copy(update={"decided_by": actor.subject})
            return await repo.record_decision(approval_id, decision)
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
async def get_approval(
    approval_id: str,
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("approval:request:read:all")),
) -> ApprovalRequest:
    repo = ApprovalRepository(session)
    stored = await repo.get_request(approval_id)
    if stored:
        enforce_tenant(actor, await repo.get_tenant_for_request(approval_id))
        return stored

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
async def expire_stale(
    actor: ActorContext = Depends(require_permission("approval:request:expire")),
) -> dict:
    count = _engine.expire_stale()
    logger.info("Expired stale approval requests", count=count, actor=actor.subject)
    return {"expired_count": count}
