# ADR-005: PostgreSQL as Primary State Store with In-Memory Phase 1 Fallback

**Status:** Accepted  
**Date:** 2026-05-16  
**EAAP Document Reference:** EAAP-ARCH-006 v1.0 (Deployment Model)  

---

## Decision

Use PostgreSQL (asyncpg/SQLAlchemy) as the primary persistent store for all EAAP services. In Phase 1, services use in-memory structures with the same interface contracts, allowing the full platform to run without a database.

## Rationale

- PostgreSQL's ACID guarantees suit audit trail immutability (GR-008)
- SQL rules (`NO UPDATE`, `NO DELETE`) on `audit_events` enforce append-only at database level, not just application layer
- asyncpg provides non-blocking I/O compatible with FastAPI's event loop
- Air-gapped deployments run PostgreSQL locally — no cloud dependency
- In-memory Phase 1 fallback means all services can be unit-tested and demonstrated without Docker

## Consequences

- All services inject `AsyncSession` via FastAPI dependency injection
- Repositories abstract SQL from business logic
- Schema migrations use Alembic (Phase 2)
- Phase 1 in-memory state is non-durable — data is lost on restart (acceptable for dev/test)
