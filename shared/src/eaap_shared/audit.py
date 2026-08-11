"""Audit trail utilities per GR-008 - Immutable, append-only, cryptographically chained."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

from .enums import AuditEventType, DomainType, GovernanceVerdict, GoverningRule
from .models import AuditEvent


def _hash_event(event: AuditEvent) -> str:
    """Produce a SHA-256 hash of the event payload for chain integrity."""
    payload = {
        "event_id": event.event_id,
        "event_type": event.event_type,
        "correlation_id": event.correlation_id,
        "occurred_at": event.occurred_at.isoformat(),
        "actor": event.actor,
        "tenant_id": event.tenant_id,
        "payload": event.payload,
        "previous_event_hash": event.previous_event_hash,
    }
    serialised = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha256(serialised.encode()).hexdigest()


def seal_event(event: AuditEvent, previous_hash: Optional[str] = None) -> AuditEvent:
    """Attach chain hash to an audit event before persisting.

    Implements cryptographic chaining for tamper evidence (GR-008).
    The event is returned as a new instance - original is not mutated.
    """
    chained = event.model_copy(update={"previous_event_hash": previous_hash})
    event_hash = _hash_event(chained)
    return chained.model_copy(update={"event_hash": event_hash})


def verify_chain(events: List[AuditEvent]) -> List[Dict[str, Any]]:
    """Verify the integrity of an audit chain.

    Returns a list of violation records; empty list means chain is intact.
    """
    violations: List[Dict[str, Any]] = []
    previous_hash: Optional[str] = None

    for i, event in enumerate(events):
        expected_hash = _hash_event(event.model_copy(update={"event_hash": None}))
        if event.event_hash != expected_hash:
            violations.append(
                {
                    "index": i,
                    "event_id": event.event_id,
                    "violation": "hash_mismatch",
                    "stored_hash": event.event_hash,
                    "computed_hash": expected_hash,
                }
            )
        if i > 0 and event.previous_event_hash != previous_hash:
            violations.append(
                {
                    "index": i,
                    "event_id": event.event_id,
                    "violation": "chain_broken",
                    "expected_previous": previous_hash,
                    "stored_previous": event.previous_event_hash,
                }
            )
        previous_hash = event.event_hash

    return violations


def build_audit_event(
    event_type: AuditEventType,
    correlation_id: str,
    actor: str,
    tenant_id: str,
    payload: Dict[str, Any],
    domain: Optional[DomainType] = None,
    verdict: Optional[GovernanceVerdict] = None,
    governing_rules_evaluated: Optional[List[GoverningRule]] = None,
) -> AuditEvent:
    """Construct an audit event with all mandatory EAAP fields."""
    return AuditEvent(
        event_type=event_type,
        correlation_id=correlation_id,
        actor=actor,
        tenant_id=tenant_id,
        payload=payload,
        domain=domain,
        verdict=verdict,
        governing_rules_evaluated=governing_rules_evaluated or [],
    )
