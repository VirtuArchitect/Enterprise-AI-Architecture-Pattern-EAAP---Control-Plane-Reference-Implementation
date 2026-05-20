"""Execution Gateway API routes."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel

from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from eaap_shared.models import ExecutionToken, RollbackPlan

from ..gateway import AutomationGateway, ExecutionRequest
from ..token_validator import TokenValidationError

router = APIRouter()
logger = get_logger(__name__)
_gateway = AutomationGateway()


class GatewayExecuteRequest(BaseModel):
    token: ExecutionToken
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
) -> GatewayExecuteResponse:
    correlation_id = x_correlation_id or payload.token.correlation_id

    bind_request_context(
        correlation_id=correlation_id,
        tenant_id=payload.tenant_id,
        actor=payload.requesting_actor,
        service="eaap-execution-gateway",
    )

    try:
        request = ExecutionRequest(
            token=payload.token,
            action=payload.action,
            parameters=payload.parameters,
            requesting_actor=payload.requesting_actor,
            tenant_id=payload.tenant_id,
            idempotency_key=payload.idempotency_key,
        )

        result = await _gateway.execute(request, rollback_plan=payload.rollback_plan)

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
