"""Orchestrator API routes."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Header, HTTPException, status

from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from eaap_shared.models import OrchestrationRequest, OrchestrationResponse

from ..pipelines.orchestration_pipeline import OrchestrationPipeline

router = APIRouter()
logger = get_logger(__name__)
_pipeline = OrchestrationPipeline()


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
        response = await _pipeline.execute(request)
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
) -> OrchestrationResponse:
    # Phase 1 stub - Phase 2 will query the audit store
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Result retrieval requires audit service integration (Phase 2).",
    )
