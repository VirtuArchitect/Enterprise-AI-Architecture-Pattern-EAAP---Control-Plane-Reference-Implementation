"""Governance Engine API routes."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel

from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from eaap_shared.models import (
    ConflictRecord,
    DomainRecommendation,
    ExecutionToken,
    GovernanceDecision,
    OrchestrationRequest,
    RollbackPlan,
)

from ..engine import GovernanceEngine

router = APIRouter()
logger = get_logger(__name__)
_engine = GovernanceEngine()


class GovernanceEvaluationRequest(BaseModel):
    request: OrchestrationRequest
    recommendations: List[DomainRecommendation]
    conflicts: Optional[List[ConflictRecord]] = None
    rollback_plan: Optional[RollbackPlan] = None
    execution_token: Optional[ExecutionToken] = None


@router.post(
    "/evaluate",
    response_model=GovernanceDecision,
    summary="Evaluate governing rules for an orchestration request",
    description=(
        "Evaluates all EAAP governing rules (GR-001 to GR-011) against the provided "
        "orchestration request and domain recommendations. Returns a binding governance "
        "decision with PROCEED / ESCALATE / BLOCK verdict."
    ),
    status_code=status.HTTP_200_OK,
)
async def evaluate_governance(
    payload: GovernanceEvaluationRequest,
    x_correlation_id: Optional[str] = Header(None),
) -> GovernanceDecision:
    correlation_id = x_correlation_id or payload.request.correlation_id

    bind_request_context(
        correlation_id=correlation_id,
        tenant_id=payload.request.tenant_id,
        actor=payload.request.submitted_by,
        service="eaap-governance",
    )

    try:
        logger.info(
            "Governance evaluation started",
            num_recommendations=len(payload.recommendations),
            num_conflicts=len(payload.conflicts or []),
        )

        decision = _engine.evaluate(
            request=payload.request,
            recommendations=payload.recommendations,
            conflicts=payload.conflicts,
            rollback_plan=payload.rollback_plan,
            execution_token=payload.execution_token,
        )

        logger.info(
            "Governance evaluation complete",
            verdict=decision.verdict,
            confidence=decision.aggregate_confidence,
            blocking_rules=[r.value for r in decision.blocking_rules],
        )

        return decision

    except Exception as exc:
        logger.error("Governance evaluation failed", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Governance evaluation failed: {exc}",
        ) from exc
    finally:
        clear_request_context()
