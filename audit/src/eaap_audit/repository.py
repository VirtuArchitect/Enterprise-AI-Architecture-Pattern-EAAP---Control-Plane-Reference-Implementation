"""Audit event repository - append-only PostgreSQL persistence (GR-008).

All writes go through this repository. Updates and deletes are structurally
prohibited by both application-layer enforcement and SQL rules on the table.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from eaap_shared.audit import seal_event, verify_chain
from eaap_shared.enums import AuditEventType
from eaap_shared.logging import get_logger
from eaap_shared.models import AuditEvent

logger = get_logger(__name__)


class AuditRepository:
    """Append-only repository for audit events.

    Implements GR-008: immutable audit trail with cryptographic chain integrity.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(self, event: AuditEvent) -> AuditEvent:
        """Append a new event to the audit chain.

        Fetches the hash of the most recent event for this correlation_id
        to maintain chain integrity, seals the event, then inserts it.
        """
        previous_hash = await self._get_last_hash(event.correlation_id)
        sealed = seal_event(event, previous_hash)

        await self._session.execute(
            text("""
                INSERT INTO audit_events (
                    event_id, event_type, correlation_id, occurred_at,
                    actor, tenant_id, domain, payload,
                    governing_rules_evaluated, verdict,
                    previous_event_hash, event_hash
                ) VALUES (
                    :event_id, :event_type, :correlation_id, :occurred_at,
                    :actor, :tenant_id, :domain, :payload,
                    :governing_rules_evaluated, :verdict,
                    :previous_event_hash, :event_hash
                )
            """),
            {
                "event_id": sealed.event_id,
                "event_type": sealed.event_type.value,
                "correlation_id": sealed.correlation_id,
                "occurred_at": sealed.occurred_at,
                "actor": sealed.actor,
                "tenant_id": sealed.tenant_id,
                "domain": sealed.domain.value if sealed.domain else None,
                "payload": json.dumps(sealed.payload),
                "governing_rules_evaluated": [r.value for r in sealed.governing_rules_evaluated],
                "verdict": sealed.verdict.value if sealed.verdict else None,
                "previous_event_hash": sealed.previous_event_hash,
                "event_hash": sealed.event_hash,
            },
        )
        await self._session.commit()
        logger.info(
            "Audit event appended",
            event_id=sealed.event_id,
            event_type=sealed.event_type.value,
            correlation_id=sealed.correlation_id,
        )
        return sealed

    async def get_chain(
        self,
        correlation_id: str,
        tenant_id: Optional[str] = None,
    ) -> List[AuditEvent]:
        """Retrieve all events for a correlation ID, ordered by occurrence time."""
        query = """
            SELECT event_id, event_type, correlation_id, occurred_at,
                   actor, tenant_id, domain, payload,
                   governing_rules_evaluated, verdict,
                   previous_event_hash, event_hash
            FROM audit_events
            WHERE correlation_id = :correlation_id
        """
        params: dict = {"correlation_id": correlation_id}
        if tenant_id:
            query += " AND tenant_id = :tenant_id"
            params["tenant_id"] = tenant_id
        query += " ORDER BY occurred_at ASC"

        result = await self._session.execute(text(query), params)
        rows = result.fetchall()
        return [self._row_to_event(row) for row in rows]

    async def verify_chain_integrity(self, correlation_id: str) -> List[dict]:
        """Verify chain integrity for a correlation ID.

        Returns list of violations; empty means chain is intact.
        """
        events = await self.get_chain(correlation_id)
        violations = verify_chain(events)
        if violations:
            logger.error(
                "Audit chain integrity violation detected",
                correlation_id=correlation_id,
                violations=violations,
            )
        return violations

    async def query_by_tenant(
        self,
        tenant_id: str,
        event_type: Optional[AuditEventType] = None,
        from_dt: Optional[datetime] = None,
        to_dt: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AuditEvent]:
        """Query audit events for a tenant with optional filters."""
        query = """
            SELECT event_id, event_type, correlation_id, occurred_at,
                   actor, tenant_id, domain, payload,
                   governing_rules_evaluated, verdict,
                   previous_event_hash, event_hash
            FROM audit_events
            WHERE tenant_id = :tenant_id
        """
        params: dict = {"tenant_id": tenant_id}
        if event_type:
            query += " AND event_type = :event_type"
            params["event_type"] = event_type.value
        if from_dt:
            query += " AND occurred_at >= :from_dt"
            params["from_dt"] = from_dt
        if to_dt:
            query += " AND occurred_at <= :to_dt"
            params["to_dt"] = to_dt
        query += " ORDER BY occurred_at DESC LIMIT :limit OFFSET :offset"
        params["limit"] = limit
        params["offset"] = offset

        result = await self._session.execute(text(query), params)
        return [self._row_to_event(row) for row in result.fetchall()]

    async def _get_last_hash(self, correlation_id: str) -> Optional[str]:
        result = await self._session.execute(
            text("""
                SELECT event_hash FROM audit_events
                WHERE correlation_id = :correlation_id
                ORDER BY occurred_at DESC
                LIMIT 1
            """),
            {"correlation_id": correlation_id},
        )
        row = result.fetchone()
        return row[0] if row else None

    def _row_to_event(self, row) -> AuditEvent:
        from eaap_shared.enums import AuditEventType, DomainType, GovernanceVerdict, GoverningRule
        return AuditEvent(
            event_id=str(row[0]),
            event_type=AuditEventType(row[1]),
            correlation_id=str(row[2]),
            occurred_at=row[3],
            actor=row[4],
            tenant_id=row[5],
            domain=DomainType(row[6]) if row[6] else None,
            payload=json.loads(row[7]) if isinstance(row[7], str) else row[7],
            governing_rules_evaluated=[GoverningRule(r) for r in (row[8] or [])],
            verdict=GovernanceVerdict(row[9]) if row[9] else None,
            previous_event_hash=row[10],
            event_hash=row[11],
        )
