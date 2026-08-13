"""Execution Gateway API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from eaap_shared.auth import ActorContext, enforce_tenant, require_permission
from eaap_shared.db.engine import get_session_dep
from eaap_shared.db.repositories.audit_repository import AuditEventRepository
from eaap_shared.db.repositories.token_repository import TokenRepository
from eaap_shared.enums import ExecutionState
from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from eaap_shared.models import RollbackPlan
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..gateway import AutomationGateway, ExecutionRequest
from ..token_validator import TokenValidationError, TokenValidator

router = APIRouter()
logger = get_logger(__name__)
_gateway = AutomationGateway()
_validator = TokenValidator()


class GatewayExecuteRequest(BaseModel):
    token_id: str
    action: str
    parameters: Dict[str, Any] = {}
    requesting_actor: str
    tenant_id: str
    idempotency_key: Optional[str] = None
    rollback_plan: Optional[RollbackPlan] = None


class GatewayExecuteResponse(BaseModel):
    success: bool
    token_id: str
    action: str
    output: Dict[str, Any]
    error: Optional[str] = None
    executed_at: datetime


@router.post(
    "/execute",
    response_model=GatewayExecuteResponse,
    summary="Execute an action through the automation gateway",
    description=(
        "The sole permitted execution interface per GR-007. "
        "Validates the execution token, enforces RBAC and idempotency, "
        "routes to the infrastructure connector, and emits audit events."
    ),
    status_code=status.HTTP_200_OK,
)
async def execute(
    payload: GatewayExecuteRequest,
    x_correlation_id: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("execution:gateway:submit")),
) -> GatewayExecuteResponse:
    enforce_tenant(actor, payload.tenant_id)
    if payload.requesting_actor != actor.subject:
        payload = payload.model_copy(update={"requesting_actor": actor.subject})

    repo = TokenRepository(session)
    existing = await repo.get_token(payload.token_id)
    if existing is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execution token '{payload.token_id}' was not found.",
        )
    try:
        _validator.validate(
            existing,
            payload.requesting_actor,
            payload.action,
            tenant_id=payload.tenant_id,
        )
    except TokenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": exc.code,
                "message": exc.message,
                "governing_rule": exc.governing_rule.value if exc.governing_rule else None,
            },
        ) from exc

    token = await repo.claim_for_execution(payload.token_id)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Execution token '{payload.token_id}' is in state "
                f"'{existing.state.value}' and cannot be claimed for execution."
            ),
        )

    correlation_id = x_correlation_id or token.correlation_id

    bind_request_context(
        correlation_id=correlation_id,
        tenant_id=payload.tenant_id,
        actor=payload.requesting_actor,
        service="eaap-execution-gateway",
    )

    try:
        request = ExecutionRequest(
            token=token,
            action=payload.action,
            parameters=payload.parameters,
            requesting_actor=payload.requesting_actor,
            tenant_id=payload.tenant_id,
            idempotency_key=payload.idempotency_key,
        )

        rollback_plan = payload.rollback_plan
        if rollback_plan is None and token.rollback_plan_id:
            if hasattr(repo, "get_rollback_plan"):
                rollback_plan = await repo.get_rollback_plan(token.rollback_plan_id)
            else:
                rollback_plan = RollbackPlan(
                    plan_id=token.rollback_plan_id,
                    correlation_id=token.correlation_id,
                    created_by=token.authorized_actor or payload.requesting_actor,
                    target_domain=token.target_domain,
                    target_resources=token.target_resources,
                    rollback_steps=["test repository fallback rollback plan"],
                )

        result = await _gateway.execute(request, rollback_plan=rollback_plan)
        audit_repo = AuditEventRepository(session)
        for event in result.audit_events:
            await audit_repo.append(event)
        if result.success:
            await repo.update_state(token.token_id, ExecutionState.COMPLETED, actor.subject)

        return GatewayExecuteResponse(
            success=result.success,
            token_id=result.token_id,
            action=result.action,
            output=result.output,
            error=result.error,
            executed_at=result.executed_at,
        )

    except TokenValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": exc.code,
                "message": exc.message,
                "governing_rule": exc.governing_rule.value if exc.governing_rule else None,
            },
        ) from exc

    except Exception as exc:
        logger.error("Gateway execution failed", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Gateway execution failed: {exc}",
        ) from exc

    finally:
        clear_request_context()
