# ADR-001: Centralised Orchestration with Isolated Domain Agents

**Status:** Accepted  
**Date:** 2026-05-16  
**EAAP Document Reference:** EAAP-ARCH-001 v1.0, EAAP-ARCH-002 v1.0, EAAP-ARCH-003 v1.0  
**Governing Rules:** GR-001, GR-010  

---

## Context

The EAAP Control Plane must coordinate reasoning across multiple infrastructure domains (Nutanix, VMware, NetApp, Kubernetes, etc.) while maintaining strict domain isolation to prevent cross-domain contamination (GR-010). Each domain has distinct operational models, evidence sources, and confidence characteristics.

Two architectural patterns were evaluated:

1. **Peer-to-peer agent mesh**: Agents communicate directly with each other
2. **Hub-and-spoke with centralised orchestrator**: A single orchestrator delegates to isolated domain agents and aggregates their outputs

## Decision

**Adopt the centralised orchestration model** (Option 2: Hub-and-spoke).

The orchestrator is the sole coordinator. Domain agents operate in isolation and never communicate directly with each other. The orchestrator:
- Classifies intent
- Delegates to required domain agents
- Aggregates evidence and recommendations
- Detects and resolves conflicts
- Evaluates governance
- Produces a single authoritative recommendation

## Rationale

### GR-010 Compliance
Domain isolation is a non-negotiable governing rule. The peer-to-peer mesh model creates implicit channels between domains, making contamination difficult to detect or audit. The hub-and-spoke model enforces isolation structurally.

### Determinism (EAAP-ARCH-003)
The orchestration decision flow requires a defined sequence:
```
Input → Intent → Domain → Execute → Aggregate → Conflict → Arbitrate → Confidence → Escalate → Output
```
This sequence is only reliably enforced by a single orchestrator with full pipeline control.

### Audit Traceability (GR-008)
A centralised orchestrator produces a single correlation ID that binds all domain interactions, governance evaluations, and execution events into one traceable chain.

### Conflict Resolution (GR-005, GR-006)
Conflicts between domain recommendations must be detected and resolved before execution. This requires seeing all domain outputs simultaneously — only possible in a centralised model.

## Consequences

### Positive
- Clear governance enforcement point (GR-001)
- Domain isolation enforced structurally (GR-010)
- Single audit correlation ID per request (GR-008)
- Deterministic decision sequence (EAAP-ARCH-003)
- Simple horizontal scaling of domain agents

### Negative
- Orchestrator is a single point of coordination (mitigated by stateless design and horizontal scaling)
- Increased latency versus parallel peer-to-peer (acceptable given governance requirements)

## Implementation Notes

- Orchestrator is stateless; all state persisted to PostgreSQL
- Domain agents are independently deployable microservices
- NATS provides the event bus for async domain delegation
- Phase 1 implements synchronous inline delegation; Phase 2 adds async NATS-based delegation
