# ADR-006: NATS JetStream as Event Bus

**Status:** Accepted  
**Date:** 2026-05-16  

---

## Decision

Use NATS JetStream for all asynchronous inter-service communication. NATS is preferred over Kafka for this use case due to lower operational overhead and native Go binary (air-gapped friendly).

## Rationale

- JetStream provides at-least-once delivery with persistent replay
- NATS binaries are small (~20MB), suitable for air-gapped environments
- Subject hierarchy maps cleanly to EAAP service boundaries
- Fan-out to audit service is trivially implemented via `eaap.audit.>` wildcards
- Phase 1 uses synchronous inline calls; NATS is additive when wired in Phase 2

## Stream Retention

- Orchestration events: 7 days
- Audit events: 365 days (GR-008 compliance)
- Approval events: 90 days (approval history retention)

## Consequences

- EventBus singleton gracefully degrades when NATS is unavailable
- Services fall back to direct HTTP calls if NATS is not connected
- JetStream consumers are pull-based for predictable load management
