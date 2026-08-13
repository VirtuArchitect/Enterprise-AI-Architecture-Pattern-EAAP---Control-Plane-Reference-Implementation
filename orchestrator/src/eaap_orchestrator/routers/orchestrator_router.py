"""Orchestrator API routes."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from eaap_audit.repository import AuditRepository
from eaap_shared.audit import build_audit_event
from eaap_shared.auth import (
    ActorContext,
    enforce_permission,
    enforce_tenant,
    rbac_mode,
    require_permission,
)
from eaap_shared.db.engine import get_session_dep
from eaap_shared.db.repositories.approval_repository import ApprovalRepository
from eaap_shared.db.repositories.orchestration_repository import OrchestrationRepository
from eaap_shared.db.repositories.token_repository import TokenRepository
from eaap_shared.enums import ApprovalTier, AuditEventType, ExecutionState, GovernanceVerdict
from eaap_shared.integrations.itsm import get_itsm_connector
from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from eaap_shared.messaging.bus import Subjects, get_bus
from eaap_shared.models import (
    ExecutionToken,
    OrchestrationHistoryItem,
    OrchestrationRequest,
    OrchestrationResponse,
    RollbackPlan,
)
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..pipelines.orchestration_pipeline import OrchestrationPipeline

router = APIRouter()
logger = get_logger(__name__)
_pipeline = OrchestrationPipeline.from_environment()


async def _publish_event(subject: str, payload: dict) -> None:
    try:
        bus = await get_bus()
        await bus.publish(subject, payload)
    except Exception as exc:
        logger.debug("Event bus publish skipped", subject=subject, error=str(exc))


async def _append_audit(
    session: AsyncSession,
    event_type: AuditEventType,
    request: OrchestrationRequest,
    payload: dict,
    response: Optional[OrchestrationResponse] = None,
) -> None:
    try:
        event = build_audit_event(
            event_type=event_type,
            correlation_id=request.correlation_id,
            actor=request.submitted_by,
            tenant_id=request.tenant_id,
            payload=payload,
            verdict=response.governance.verdict if response else None,
            governing_rules_evaluated=[
                item.rule for item in response.governance.rule_evaluations
            ] if response else [],
        )
        sealed = await AuditRepository(session).append(event)
        await _publish_event(Subjects.AUDIT_EVENT, sealed.model_dump(mode="json"))
    except Exception as exc:
        logger.warning("Failed to append audit event", event_type=event_type.value, error=str(exc))


def _build_token_rollback_plan(
    request: OrchestrationRequest,
    response: OrchestrationResponse,
) -> RollbackPlan:
    rollback_steps: list[str] = []
    target_resources: list[str] = []
    if not response.domain_recommendations:
        raise ValueError("Cannot issue an execution token without domain recommendations.")
    for rec in response.domain_recommendations:
        rollback_steps.extend(f"[{rec.domain.value}] {step}" for step in rec.rollback_steps)
        target_resources.extend(rec.preconditions)
    primary = response.domain_recommendations[0]
    return RollbackPlan(
        correlation_id=response.correlation_id,
        created_by=request.submitted_by,
        target_domain=primary.domain,
        target_resources=target_resources or ["execution-targets-derived-during-approval"],
        rollback_steps=rollback_steps or ["No state change expected; validate no-op execution output."],
        automated_rollback_available=False,
        manual_intervention_required=bool(rollback_steps),
    )


def _issue_token_for_response(
    request: OrchestrationRequest,
    response: OrchestrationResponse,
    rollback_plan: RollbackPlan,
) -> ExecutionToken:
    primary = response.domain_recommendations[0]
    allowed_actions = ["read", "validate", "report"]
    if response.required_approval_tier != ApprovalTier.TIER_0:
        allowed_actions.append("execute")
    return ExecutionToken(
        correlation_id=response.correlation_id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        state=ExecutionState.APPROVED,
        approved_by=(
            ["governance-engine/tier0-auto"]
            if response.required_approval_tier == ApprovalTier.TIER_0
            else response.approval_request.approved_by if response.approval_request else []
        ),
        required_approvers=0
        if response.required_approval_tier == ApprovalTier.TIER_0
        else response.approval_request.required_approvers if response.approval_request else 1,
        authorized_actor=request.submitted_by,
        tenant_id=request.tenant_id,
        allowed_actions=allowed_actions,
        target_domain=primary.domain,
        target_resources=primary.preconditions,
        blast_radius=primary.blast_radius,
        rollback_plan_id=rollback_plan.plan_id,
    )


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
    actor: ActorContext = Depends(require_permission("orchestrator:request:submit")),
) -> OrchestrationResponse:
    if x_correlation_id:
        request = request.model_copy(update={"correlation_id": x_correlation_id})
    enforce_tenant(actor, request.tenant_id)

    bind_request_context(
        correlation_id=request.correlation_id,
        tenant_id=request.tenant_id,
        actor=request.submitted_by,
        service="eaap-orchestrator",
    )

    try:
        logger.info("Orchestration request received", intent=request.intent[:100])
        repo = OrchestrationRepository(session)
        try:
            await repo.save_request(request)
        except Exception as exc:
            logger.warning("Failed to persist orchestration request", error=str(exc))
        await _append_audit(
            session,
            AuditEventType.REQUEST_RECEIVED,
            request,
            {
                "intent_excerpt": request.intent[:250],
                "requested_domains": [
                    domain.value for domain in (request.requested_domains or [])
                ],
                "change_request_id": request.change_request_id,
            },
        )
        await _publish_event(Subjects.ORCHESTRATION_REQUEST, request.model_dump(mode="json"))

        response = await _pipeline.execute(request)
        token_repo = TokenRepository(session)
        if response.execution_token:
            rollback_plan = _build_token_rollback_plan(request, response)
            execution_token = _issue_token_for_response(request, response, rollback_plan)
            await token_repo.save_rollback_plan(rollback_plan)
            await token_repo.save_token(execution_token)
            response = response.model_copy(update={"execution_token": execution_token})
        try:
            await repo.save_response(response)
        except Exception as exc:
            logger.warning("Failed to persist orchestration response", error=str(exc))
        await _append_audit(
            session,
            AuditEventType.DOMAIN_DELEGATED,
            request,
            {
                "domains": [rec.domain.value for rec in response.domain_recommendations],
                "recommendation_ids": [
                    rec.recommendation_id for rec in response.domain_recommendations
                ],
            },
            response,
        )
        await _append_audit(
            session,
            AuditEventType.GOVERNANCE_EVALUATED,
            request,
            {
                "decision": response.decision.value,
                "governance_verdict": response.governance.verdict.value,
                "aggregate_confidence": response.aggregate_confidence,
                "policy_violations": [
                    violation.model_dump(mode="json")
                    for violation in response.policy_violations
                ],
            },
            response,
        )
        if response.approval_request:
            try:
                await ApprovalRepository(session).save_request(response.approval_request)
            except Exception as exc:
                logger.warning("Failed to persist approval request", error=str(exc))
            await _append_audit(
                session,
                AuditEventType.APPROVAL_REQUESTED,
                request,
                response.approval_request.model_dump(mode="json"),
                response,
            )
            await _publish_event(
                Subjects.APPROVAL_REQUEST,
                response.approval_request.model_dump(mode="json"),
            )
        if response.execution_token:
            await _append_audit(
                session,
                AuditEventType.TOKEN_ISSUED,
                request,
                response.execution_token.model_dump(mode="json"),
                response,
            )
            await _publish_event(
                Subjects.EXECUTION_TOKEN_ISSUED,
                response.execution_token.model_dump(mode="json"),
            )
        if request.change_request_id:
            connector = get_itsm_connector()
            if connector:
                pushed = await connector.push_governance_decision(
                    request.change_request_id,
                    response,
                )
                await _append_audit(
                    session,
                    AuditEventType.APPROVAL_REQUESTED,
                    request,
                    {
                        "itsm_provider": "configured",
                        "change_request_id": request.change_request_id,
                        "governance_push_success": pushed,
                    },
                    response,
                )
        await _publish_event(Subjects.ORCHESTRATION_RESPONSE, response.model_dump(mode="json"))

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


@router.post(
    "/{correlation_id}/token",
    response_model=ExecutionToken,
    summary="Issue an execution token after required approval is satisfied",
    status_code=status.HTTP_201_CREATED,
)
async def issue_execution_token(
    correlation_id: str,
    tenant_id: str = Query(..., min_length=1),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("execution:token:issue")),
) -> ExecutionToken:
    enforce_tenant(actor, tenant_id)
    orchestration_repo = OrchestrationRepository(session)
    token_repo = TokenRepository(session)
    request = await orchestration_repo.get_request(correlation_id)
    if request is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No orchestration request found for correlation_id '{correlation_id}'.",
        )
    enforce_tenant(actor, request.tenant_id)
    if request.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No orchestration request found for tenant '{tenant_id}'.",
        )

    response = await orchestration_repo.get_response(correlation_id, tenant_id)
    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No orchestration response found for correlation_id '{correlation_id}'.",
        )
    if response.governance.verdict == GovernanceVerdict.BLOCK:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Execution token cannot be issued for a blocked governance decision.",
        )

    existing_tokens = await token_repo.get_by_correlation(correlation_id)
    for token in existing_tokens:
        if token.state in (ExecutionState.APPROVED, ExecutionState.ACTIVE):
            return token

    approval = None
    if response.required_approval_tier != ApprovalTier.TIER_0:
        if not response.approval_request:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Execution token cannot be issued because no approval request was recorded.",
            )
        approval = await ApprovalRepository(session).get_request(
            response.approval_request.approval_id
        )
        if approval is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Execution token cannot be issued because the approval request is missing.",
            )
        if approval.state != ExecutionState.APPROVED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Execution token cannot be issued until approval is complete. "
                    f"Current approval state: {approval.state.value}."
                ),
            )
        response = response.model_copy(update={"approval_request": approval})

    rollback_plan = _build_token_rollback_plan(request, response)
    token = _issue_token_for_response(request, response, rollback_plan)
    await token_repo.save_rollback_plan(rollback_plan)
    await token_repo.save_token(token)
    await _append_audit(
        session,
        AuditEventType.TOKEN_ISSUED,
        request,
        {
            **token.model_dump(mode="json"),
            "issued_after_approval": response.required_approval_tier != ApprovalTier.TIER_0,
        },
        response,
    )
    await _publish_event(Subjects.EXECUTION_TOKEN_ISSUED, token.model_dump(mode="json"))
    return token


@router.get(
    "",
    response_model=list[OrchestrationHistoryItem],
    summary="Search orchestration history",
    description="Search tenant-scoped orchestration requests and latest responses.",
    status_code=status.HTTP_200_OK,
)
async def search_orchestration_history(
    tenant_id: str = Query(..., min_length=1),
    q: Optional[str] = Query(None, description="Correlation, change, user, intent, or decision text"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("orchestrator:request:read:own")),
) -> list[OrchestrationHistoryItem]:
    enforce_tenant(actor, tenant_id)
    if tenant_id != actor.tenant_id:
        enforce_permission(actor, "orchestrator:request:read:all")
    try:
        return await OrchestrationRepository(session).search(
            tenant_id=tenant_id,
            query_text=q,
            limit=limit,
            offset=offset,
        )
    except Exception as exc:
        logger.error("Orchestration history search failed", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Orchestration history unavailable: {exc}",
        ) from exc


@router.get(
    "/{correlation_id}",
    response_model=OrchestrationResponse,
    summary="Retrieve orchestration result by correlation ID",
    description="Retrieve a previously completed orchestration response.",
    status_code=status.HTTP_200_OK,
)
async def get_orchestration_result(
    correlation_id: str,
    tenant_id: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("orchestrator:request:read:own")),
) -> OrchestrationResponse:
    if tenant_id is None and rbac_mode() == "enforcing" and not actor.has_permission("orchestrator:request:read:all"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="tenant_id is required for tenant-scoped orchestration lookups.",
        )
    enforce_tenant(actor, tenant_id)
    try:
        response = await OrchestrationRepository(session).get_response(correlation_id, tenant_id)
    except Exception as exc:
        logger.error("Orchestration result lookup failed", exc_info=exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Orchestration result unavailable: {exc}",
        ) from exc

    if response is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No orchestration response found for correlation_id '{correlation_id}'.",
        )
    return response
