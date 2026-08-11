"""Audit Service API routes."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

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
) -> AuditEvent:
    sealed = await AuditRepository(session).append(payload.event)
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
) -> List[AuditEvent]:
    return await AuditRepository(session).query_by_tenant(
        tenant_id=tenant_id,
        event_type=event_type,
        from_dt=from_dt,
        to_dt=to_dt,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/events/{correlation_id}/chain",
    response_model=List[AuditEvent],
    summary="Retrieve the full audit chain for a correlation ID",
)
async def get_chain(
    correlation_id: str,
    tenant_id: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_session_dep),
) -> List[AuditEvent]:
    events = await AuditRepository(session).get_chain(correlation_id, tenant_id)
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
) -> ChainVerificationResult:
    repository = AuditRepository(session)
    events = await repository.get_chain(correlation_id)
    violations = await repository.verify_chain_integrity(correlation_id)
    return ChainVerificationResult(
        correlation_id=correlation_id,
        integrity="intact" if not violations else "violated",
        event_count=len(events),
        violations=violations,
    )
