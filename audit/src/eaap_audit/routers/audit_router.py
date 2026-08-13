"""Audit Service API routes."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from eaap_shared.auth import ActorContext, enforce_permission, enforce_tenant, require_permission
from eaap_shared.db.engine import get_session_dep
from eaap_shared.enums import AuditEventType
from eaap_shared.logging import get_logger
from eaap_shared.models import AuditEvent
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..repository import AuditRepository

router = APIRouter()
logger = get_logger(__name__)

# In-memory store for Phase 2 (replaced by DB in production via dependency injection)
_in_memory_events: List[AuditEvent] = []


class AppendEventRequest(BaseModel):
    event: AuditEvent


class ChainVerificationResult(BaseModel):
    correlation_id: str
    integrity: str  # "intact" or "violated"
    event_count: int
    violations: List[dict]


@router.post(
    "/events",
    response_model=AuditEvent,
    summary="Append an audit event (internal - service-to-service only)",
    status_code=status.HTTP_201_CREATED,
)
async def append_event(
    payload: AppendEventRequest,
    x_correlation_id: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("audit:event:write")),
) -> AuditEvent:
    sealed = await AuditRepository(session).append(payload.event)
    _in_memory_events.append(sealed)
    logger.info(
        "Audit event appended",
        event_id=sealed.event_id,
        event_type=sealed.event_type.value,
        correlation_id=sealed.correlation_id,
    )
    return sealed


@router.get(
    "/events",
    response_model=List[AuditEvent],
    summary="Query audit events by tenant",
)
async def query_events(
    tenant_id: str = Query(...),
    event_type: Optional[AuditEventType] = Query(None),
    from_dt: Optional[datetime] = Query(None),
    to_dt: Optional[datetime] = Query(None),
    limit: int = Query(100, le=1000),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("audit:event:read:own")),
) -> List[AuditEvent]:
    enforce_tenant(actor, tenant_id)
    if tenant_id != actor.tenant_id:
        enforce_permission(actor, "audit:event:read:all")
    try:
        return await AuditRepository(session).query_by_tenant(
            tenant_id=tenant_id,
            event_type=event_type,
            from_dt=from_dt,
            to_dt=to_dt,
            limit=limit,
            offset=offset,
        )
    except Exception as exc:
        logger.warning("DB audit query failed; using in-memory fallback", error=str(exc))
    results = [e for e in _in_memory_events if e.tenant_id == tenant_id]
    if event_type:
        results = [e for e in results if e.event_type == event_type]
    if from_dt:
        results = [e for e in results if e.occurred_at >= from_dt]
    if to_dt:
        results = [e for e in results if e.occurred_at <= to_dt]
    results.sort(key=lambda e: e.occurred_at, reverse=True)
    return results[offset: offset + limit]


@router.get(
    "/events/{correlation_id}/chain",
    response_model=List[AuditEvent],
    summary="Retrieve the full audit chain for a correlation ID",
)
async def get_chain(
    correlation_id: str,
    tenant_id: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("audit:event:read:own")),
) -> List[AuditEvent]:
    if tenant_id is None and not actor.has_permission("audit:event:read:all"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="tenant_id is required for tenant-scoped audit chain lookups.",
        )
    enforce_tenant(actor, tenant_id)
    try:
        events = await AuditRepository(session).get_chain(correlation_id, tenant_id)
        if events:
            if tenant_id is None and not actor.has_permission("audit:event:read:all"):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Tenant-scoped audit access is required for this chain.",
                )
            return events
    except Exception as exc:
        logger.warning("DB audit chain lookup failed; using in-memory fallback", error=str(exc))
    events = [e for e in _in_memory_events if e.correlation_id == correlation_id]
    if tenant_id:
        events = [e for e in events if e.tenant_id == tenant_id]
    events.sort(key=lambda e: e.occurred_at)
    if not events:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No audit events found for correlation_id '{correlation_id}'",
        )
    return events


@router.post(
    "/events/{correlation_id}/verify",
    response_model=ChainVerificationResult,
    summary="Verify cryptographic chain integrity for a correlation ID",
)
async def verify_chain(
    correlation_id: str,
    session: AsyncSession = Depends(get_session_dep),
    actor: ActorContext = Depends(require_permission("audit:chain:verify")),
) -> ChainVerificationResult:
    try:
        events = await AuditRepository(session).get_chain(correlation_id)
        violations = await AuditRepository(session).verify_chain_integrity(correlation_id)
        return ChainVerificationResult(
            correlation_id=correlation_id,
            integrity="intact" if not violations else "violated",
            event_count=len(events),
            violations=violations,
        )
    except Exception as exc:
        logger.warning("DB audit verification failed; using in-memory fallback", error=str(exc))
    from eaap_shared.audit import verify_chain as _verify
    events = sorted(
        [e for e in _in_memory_events if e.correlation_id == correlation_id],
        key=lambda e: e.occurred_at,
    )
    violations = _verify(events)
    return ChainVerificationResult(
        correlation_id=correlation_id,
        integrity="intact" if not violations else "violated",
        event_count=len(events),
        violations=violations,
    )
