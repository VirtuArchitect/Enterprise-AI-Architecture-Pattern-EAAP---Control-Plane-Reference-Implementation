"""Shared append-only audit repository helper."""

from __future__ import annotations

import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from eaap_shared.audit import seal_event
from eaap_shared.logging import get_logger
from eaap_shared.models import AuditEvent

logger = get_logger(__name__)


class AuditEventRepository:
    """Append audit events to the persisted hash chain."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(self, event: AuditEvent) -> AuditEvent:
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
                    :actor, :tenant_id, :domain, CAST(:payload AS jsonb),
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
                "governing_rules_evaluated": [
                    rule.value for rule in sealed.governing_rules_evaluated
                ],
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

    async def _get_last_hash(self, correlation_id: str) -> str | None:
        result = await self._session.execute(
            text("""
                SELECT event_hash
                FROM audit_events
                WHERE correlation_id = :correlation_id
                ORDER BY occurred_at DESC
                LIMIT 1
            """),
            {"correlation_id": correlation_id},
        )
        row = result.fetchone()
        return row[0] if row else None
