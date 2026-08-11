"""Execution Gateway API routes."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, Optional

from eaap_shared.db.engine import get_session_dep
from eaap_shared.db.repositories.execution_attempt_repository import ExecutionAttemptRepository
from eaap_shared.db.repositories.token_repository import TokenRepository
from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..gateway import AutomationGateway, ExecutionRequest
from ..service_clients import AuditServiceClient
from ..token_validator import TokenValidationError

router = APIRouter()
logger = get_logger(__name__)


def _audit_client() -> Optional[AuditServiceClient]:
    audit_url = os.getenv("AUDIT_SERVICE_URL")
    return AuditServiceClient(audit_url) if audit_url else None


class GatewayExecuteRequest(BaseModel):
    token_id: str
    action: str
    parameters: Dict[str, Any] = {}
    requesting_actor: str
    tenant_id: str
    idempotency_key: Optional[str] = None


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
) -> GatewayExecuteResponse:
    token_repo = TokenRepository(session)
    token = await token_repo.get_token(payload.token_id)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Execution token '{payload.token_id}' not found.",
        )
    rollback_plan = await token_repo.get_rollback_plan(token.rollback_plan_id)
    correlation_id = x_correlation_id or token.correlation_id

    bind_request_context(
        correlation_id=correlation_id,
        tenant_id=payload.tenant_id,
        actor=payload.requesting_actor,
        service="eaap-execution-gateway",
    )

    try:
        gateway = AutomationGateway(
            audit_service=_audit_client(),
            attempt_repository=ExecutionAttemptRepository(session),
            token_repository=token_repo,
        )
        request = ExecutionRequest(
            token=token,
            action=payload.action,
            parameters=payload.parameters,
            requesting_actor=payload.requesting_actor,
            tenant_id=payload.tenant_id,
            idempotency_key=payload.idempotency_key,
        )

        result = await gateway.execute(request, rollback_plan=rollback_plan)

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
