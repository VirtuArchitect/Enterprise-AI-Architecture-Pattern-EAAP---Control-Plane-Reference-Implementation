# ADR-004: Three-Verdict Governance Decision Model

**Status:** Accepted  
**Date:** 2026-05-16  
**EAAP Document Reference:** EAAP-ARCH-003 §4, EAAP-DEF-001-AMD-001 v1.3  
**Governing Rules:** GR-001 through GR-011  

---

## Context

The governance engine evaluates all 11 governing rules and must communicate its determination to the orchestrator in a form that drives deterministic downstream routing. The verdict must be unambiguous and actionable.

## Decision

**Implement a three-verdict model**: PROCEED | ESCALATE | BLOCK

### Verdict Definitions

**PROCEED**: All governing rules pass, confidence meets threshold for the required tier. Execution may proceed (subject to approval tier requirements).

**ESCALATE**: Governing rules pass but confidence is below the automated threshold, OR the blast radius requires human review, OR the Conditional Override path is triggered. Human approval workflow is initiated.

**BLOCK**: One or more blocking governing rules have failed, OR confidence is below the hard-block threshold (0.40). No execution is permitted regardless of approvals. Resolution of the blocking condition is required before re-submission.

### Conditional Override

When confidence falls below the PROCEED threshold but above the BLOCK threshold, the Conditional Override escalation path is activated. This routes to the appropriate approval tier rather than blocking outright — acknowledging that low-confidence decisions can still proceed with adequate human oversight.

## Rationale

### Determinism
A three-verdict model produces determinate routing. Every possible governance evaluation maps to exactly one verdict with exactly one downstream action. There is no ambiguous middle state.

### BLOCK vs ESCALATE Distinction
BLOCK means the request cannot proceed until a blocking condition is resolved (e.g. GR-005 conflict unresolved, GR-009 no rollback plan). ESCALATE means the request can proceed — but only after a human approves it. This distinction is critical for operational workflows.

### Conservative Default
In cases of ambiguity or exception, the governance engine defaults to ESCALATE (not BLOCK), preserving operational continuity while maintaining human oversight. BLOCK is reserved for hard structural violations.

## Consequences

### Positive
- Deterministic routing from any governance evaluation
- Clear operational semantics for operations teams
- Supports CAB workflow integration (BLOCK = requires CAB resolution; ESCALATE = standard approval)
- Conditional Override prevents over-blocking on low-confidence scenarios

### Negative
- ESCALATE with Conditional Override may feel counter-intuitive (low confidence still allows proceed)
- Requires careful communication of ESCALATE rationale to approvers

## Implementation Notes

- `GovernanceVerdict` enum: `PROCEED | ESCALATE | BLOCK`
- `GovernanceDecision.blocking_rules` identifies which GR caused a BLOCK
- `GovernanceDecision.conditional_override_applicable` flags the Conditional Override path
- Verdict determination: `governance/src/eaap_governance/engine.py: _determine_verdict`
