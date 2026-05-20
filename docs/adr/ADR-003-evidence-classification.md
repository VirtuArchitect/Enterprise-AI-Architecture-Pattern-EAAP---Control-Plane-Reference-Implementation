# ADR-003: Five-Class Evidence Classification System

**Status:** Accepted  
**Date:** 2026-05-16  
**EAAP Document Reference:** EAAP-DEF-001 §5, EAAP-ARCH-001 §4  
**Governing Rules:** GR-002, GR-003, GR-006  

---

## Context

AI recommendations must distinguish between evidence that is vendor-documented and evidence that is a heuristic guess. Without classification, all AI output looks identical to human reviewers regardless of underlying evidence quality. This creates automation bias risk and governance opacity.

## Decision

**Implement a five-class evidence taxonomy (EC-1 to EC-5)** as a mandatory field on all domain recommendations. No recommendation may be returned without classified evidence.

### Classes

| Class | Name | Weight | Description |
|-------|------|--------|-------------|
| EC-1 | Vendor-Supported | 1.00 | Official vendor documentation, support statement |
| EC-2 | Framework-Supported | 0.85 | Recognised industry framework, standard body |
| EC-3 | Best Practice | 0.70 | Established best practice, community consensus |
| EC-4 | Heuristic | 0.50 | Reasoned inference, expert judgement |
| EC-5 | Assumption | 0.30 | Unvalidated assumption, requires explicit flagging |

### Confidence Impact

Evidence class weights directly feed the confidence computation:
```
confidence = Σ(evidence_contribution × class_weight) / Σ(evidence_contribution)
```

EC-5-only evidence caps achievable confidence below the Tier-0 automated threshold, triggering human review.

## Rationale

### GR-002 Compliance
GR-002 states evidence must be classified. The five-class system provides the classification taxonomy. Absence of classification is a GR-002 violation that blocks execution.

### Transparency for Human Approvers
When a Tier 2/3 approval is required, the approver sees which evidence class underpins the recommendation. A recommendation based on EC-5 assumptions looks different to one based on EC-1 vendor documentation.

### Conservative Path Trigger (GR-006)
A recommendation with EC-4/EC-5 evidence triggers GR-006 (conservative path). This is computed automatically from the lowest_class field on EvidenceBundle.

## Consequences

### Positive
- Governance transparency: evidence quality is visible at every layer
- Automated confidence calibration from evidence class
- Triggers appropriate human review thresholds automatically
- Aligns with EAAP-DEF-001-AMD-001 (Trust Boundary Model) evidence requirements

### Negative
- Domain agents must classify evidence explicitly (cannot defer)
- EC-1 evidence requires vendor documentation references (increases agent implementation burden)

## Implementation Notes

- `EvidenceClass` enum in `shared/src/eaap_shared/enums.py`
- `EvidenceItem.evidence_class` is required (not optional)
- `EvidenceBundle.lowest_class` is derived from the worst class present
- Confidence weights in `shared/src/eaap_shared/confidence.py: EVIDENCE_CLASS_WEIGHTS`
