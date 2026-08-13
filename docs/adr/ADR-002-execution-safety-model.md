# ADR-002: Plan-Approve-Execute-Audit Execution Safety Model

**Status:** Accepted  
**Date:** 2026-05-16  
**EAAP Document Reference:** EAAP-ARCH-003A v1.0, EAAP-DEF-001 §8  
**Governing Rules:** GR-004, GR-007, GR-008, GR-009  

---

## Context

The platform must execute infrastructure changes on behalf of authorised users, but the AI layer must never directly access infrastructure systems. A safety model is required that:
- Prevents AI-layer bypass of human approval
- Enforces time-bounded execution windows
- Requires rollback plans before execution
- Produces an immutable execution record
- Supports idempotent re-execution

## Decision

**Implement the Plan-Approve-Execute-Audit (PAEA) model** with time-bound, RBAC-scoped execution tokens issued only after all governance gates are passed.

### Phases

**PLAN**: The orchestrator produces a recommendation with rollback metadata. No infrastructure access occurs.

**APPROVE**: For Tier 1+ requests, human approval is obtained via the approval workflow. An execution token is issued only after the required approval count is reached.

**EXECUTE**: The Automation Gateway is the sole execution interface. It validates:
- Token state (APPROVED, not expired, not revoked)
- Action allowlist (deny by default per GR-007)
- Rollback plan reference (GR-009)
- RBAC scope
- Idempotency key (prevents duplicate execution)

**AUDIT**: All execution events are written to the immutable audit chain before, during, and after execution (GR-008).

## Rationale

### GR-007: Automation Gateway Sole Interface
Structural enforcement: the AI layer has no credentials, no network access, and no SDK integration with infrastructure systems. All infrastructure access is mediated exclusively by the gateway.

### GR-009: Rollback Plan Required
A valid rollback plan reference must exist in the execution token, and the matching rollback plan must be supplied to the gateway. The gateway refuses to execute when the plan is missing, has the wrong correlation ID or domain, has empty rollback steps, or does not cover the requested resources. This is a structural block, not a policy advisory.

### Time-Bound Tokens
Execution tokens expire. An approval granted for a window that has passed cannot be used to execute — preventing stale approvals from authorising unintended changes (EAAP-OPS-001 concern). Tokens are scoped to tenant, authorized actor, target domain, target resources, and explicit allowed actions.

### Deny by Default
The `allowed_actions` list on every token is explicit. Any action not in that list is denied. An empty list denies all actions. Tenant, actor, and target-resource mismatches are also denied. This is enforced by the TokenValidator before any connector call.

## Consequences

### Positive
- AI layer structurally cannot access infrastructure without human approval path
- Rollback readiness enforced before execution (GR-009)
- Stale approvals cannot be exploited
- Idempotency prevents accidental duplicate execution
- Full execution trail in immutable audit log (GR-008)

### Negative
- Tier 2/3 approvals add latency to execution
- Token management introduces operational complexity (mitigated by approval workflow automation)

## Implementation Notes

- `ExecutionToken` is a Pydantic model with all validation fields
- `TokenValidator` enforces all checks in `execution-gateway/src/eaap_gateway/token_validator.py`
- Idempotency keys are stored in-memory in Phase 1; PostgreSQL in Phase 2
- Token hold is operational today: do not submit the issued `token_id` to the
  gateway after approval if conditions change.
- `POST /v1/execute/tokens/{token_id}/revoke` is not implemented in the current
  reference gateway and must not be documented as an active operational control
  until the endpoint, RBAC permission, and tests are added.
