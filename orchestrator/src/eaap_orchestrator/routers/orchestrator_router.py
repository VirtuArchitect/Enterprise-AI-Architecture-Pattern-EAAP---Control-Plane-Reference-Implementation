"""Orchestrator API routes."""

from __future__ import annotations

import os
from typing import Optional

from eaap_shared.db.engine import get_session_dep
from eaap_shared.db.repositories.orchestration_repository import OrchestrationRepository
from eaap_shared.db.repositories.token_repository import TokenRepository
from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from eaap_shared.models import OrchestrationRequest, OrchestrationResponse
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..pipelines.orchestration_pipeline import OrchestrationPipeline
from ..service_clients import ApprovalServiceClient

router = APIRouter()
logger = get_logger(__name__)


def _build_pipeline() -> OrchestrationPipeline:
    approval_url = os.getenv("APPROVAL_SERVICE_URL")
    approval_client = ApprovalServiceClient(approval_url) if approval_url else None
    try:
        from eaap_agents.registry import AgentRegistry  # type: ignore[import]

        registry = AgentRegistry()
    except Exception as exc:  # pragma: no cover - defensive fallback for partial installs
        logger.warning("Agent registry unavailable; falling back to stub domain recommendations", error=str(exc))
        registry = None
    return OrchestrationPipeline(
        domain_registry=registry,
        approval_client=approval_client,
    )


_pipeline = _build_pipeline()


@router.post(
    "/",
    response_model=OrchestrationResponse,
    summary="Submit an orchestration request",
    description=(
        "Submit a request to the EAAP orchestrator. The pipeline will classify intent, "
        "delegate to domain agents, evaluate evidence, detect conflicts, assess confidence, "
        "run all governing rules, and return a single authoritative recommendation with "
        "a binding governance verdict."
    ),
    status_code=status.HTTP_200_OK,
)
async def orchestrate(
    request: OrchestrationRequest,
    x_correlation_id: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_session_dep),
) -> OrchestrationResponse:
    if x_correlation_id:
        request = request.model_copy(update={"correlation_id": x_correlation_id})

    bind_request_context(
        correlation_id=request.correlation_id,
        tenant_id=request.tenant_id,
        actor=request.submitted_by,
        service="eaap-orchestrator",
    )

    try:
        logger.info("Orchestration request received", intent=request.intent[:100])
        orchestration_repo = OrchestrationRepository(session)
        token_repo = TokenRepository(session)
        await orchestration_repo.save_request(request)
        response = await _pipeline.execute(request)
        await orchestration_repo.save_response(response)
        if response.rollback_plan:
            await token_repo.save_rollback_plan(response.rollback_plan)
        if response.execution_token:
            await token_repo.save_token(response.execution_token)
        logger.info(
            "Orchestration response produced",
            decision=response.decision.value,
            confidence=response.aggregate_confidence,
        )
        return response

    except Exception as exc:
        logger.error("Orchestration failed", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Orchestration pipeline failed: {exc}",
        ) from exc
    finally:
        clear_request_context()


@router.get(
    "/{correlation_id}",
    response_model=OrchestrationResponse,
    summary="Retrieve orchestration result by correlation ID",
    description="Retrieve a previously completed orchestration response. Requires audit service.",
    status_code=status.HTTP_200_OK,
)
async def get_orchestration_result(
    correlation_id: str,
    tenant_id: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_session_dep),
) -> OrchestrationResponse:
    response = await OrchestrationRepository(session).get_response(correlation_id, tenant_id)
    if not response:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Orchestration result '{correlation_id}' not found.",
        )
    return response
