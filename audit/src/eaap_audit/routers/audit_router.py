"""Audit Service API routes."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel

from eaap_shared.enums import AuditEventType
from eaap_shared.logging import bind_request_context, clear_request_context, get_logger
from eaap_shared.models import AuditEvent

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
) -> AuditEvent:
    from eaap_shared.audit import seal_event
    previous_hash = None
    matching = [e for e in _in_memory_events if e.correlation_id == payload.event.correlation_id]
    if matching:
        previous_hash = matching[-1].event_hash

    sealed = seal_event(payload.event, previous_hash)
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
) -> List[AuditEvent]:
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
) -> List[AuditEvent]:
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
async def verify_chain(correlation_id: str) -> ChainVerificationResult:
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
