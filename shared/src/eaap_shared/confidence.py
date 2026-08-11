"""Confidence evaluation engine per EAAP-ARCH-003 §4 (Confidence & Uncertainty Model).

GR-003: Confidence must be quantified.
Confidence < threshold triggers Conditional Override (escalation), not blocking.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from .enums import ApprovalTier, EvidenceClass, GoverningRule, GoverningRuleResult
from .models import (
    DomainRecommendation,
    EvidenceBundle,
    EvidenceItem,
    GoverningRuleEvaluation,
)

# Evidence class confidence weights per EAAP-DEF-001 §5
EVIDENCE_CLASS_WEIGHTS: Dict[EvidenceClass, float] = {
    EvidenceClass.VENDOR_SUPPORTED: 1.00,
    EvidenceClass.FRAMEWORK_SUPPORTED: 0.85,
    EvidenceClass.BEST_PRACTICE: 0.70,
    EvidenceClass.HEURISTIC: 0.50,
    EvidenceClass.ASSUMPTION: 0.30,
}

# Confidence thresholds by approval tier
# Below PROCEED threshold → ESCALATE (Conditional Override)
# Below BLOCK threshold → BLOCK
CONFIDENCE_THRESHOLDS: Dict[str, float] = {
    "proceed_automated": 0.85,  # T0: fully automated
    "proceed_tier1": 0.70,  # T1: single approver
    "proceed_tier2": 0.55,  # T2: dual approver
    "escalate_minimum": 0.40,  # Below this → BLOCK regardless of tier
}


def compute_evidence_confidence(bundle: EvidenceBundle) -> float:
    """Compute weighted aggregate confidence from an evidence bundle."""
    if not bundle.items:
        return 0.0

    total_weight = 0.0
    weighted_sum = 0.0

    for item in bundle.items:
        class_weight = EVIDENCE_CLASS_WEIGHTS.get(item.evidence_class, 0.3)
        contribution = item.confidence_contribution * class_weight
        weighted_sum += contribution
        total_weight += item.confidence_contribution

    if total_weight == 0.0:
        return 0.0

    return round(weighted_sum / total_weight, 4)


def derive_lowest_evidence_class(items: List[EvidenceItem]) -> EvidenceClass:
    """Return the evidence class with the lowest confidence weight in a set of items."""
    if not items:
        return EvidenceClass.ASSUMPTION

    order = [
        EvidenceClass.VENDOR_SUPPORTED,
        EvidenceClass.FRAMEWORK_SUPPORTED,
        EvidenceClass.BEST_PRACTICE,
        EvidenceClass.HEURISTIC,
        EvidenceClass.ASSUMPTION,
    ]
    classes_present = {item.evidence_class for item in items}
    for cls in reversed(order):
        if cls in classes_present:
            return cls
    return EvidenceClass.ASSUMPTION


def aggregate_domain_confidences(
    recommendations: List[DomainRecommendation],
) -> float:
    """Aggregate confidence scores from multiple domain recommendations.

    Uses harmonic mean to penalise low outliers (conservative per GR-006).
    """
    if not recommendations:
        return 0.0

    scores = [r.confidence_score for r in recommendations]
    n = len(scores)
    harmonic = n / sum(1.0 / s if s > 0 else 1.0 / 0.001 for s in scores)
    return round(harmonic, 4)


def required_approval_tier_from_confidence(
    confidence: float,
    max_blast_radius_tier: ApprovalTier,
) -> Tuple[ApprovalTier, bool]:
    """Determine required approval tier from confidence and blast radius.

    Returns (tier, conditional_override_applicable).
    Blast radius can only escalate the tier, never lower it.
    """
    if confidence >= CONFIDENCE_THRESHOLDS["proceed_automated"]:
        confidence_tier = ApprovalTier.TIER_0
    elif confidence >= CONFIDENCE_THRESHOLDS["proceed_tier1"]:
        confidence_tier = ApprovalTier.TIER_1
    elif confidence >= CONFIDENCE_THRESHOLDS["proceed_tier2"]:
        confidence_tier = ApprovalTier.TIER_2
    elif confidence >= CONFIDENCE_THRESHOLDS["escalate_minimum"]:
        confidence_tier = ApprovalTier.TIER_3
    else:
        # Below minimum escalation threshold → Conditional Override
        return ApprovalTier.TIER_3, True

    # Tier is the higher (more restrictive) of confidence-derived and blast-radius-derived
    tier_order = [
        ApprovalTier.TIER_0,
        ApprovalTier.TIER_1,
        ApprovalTier.TIER_2,
        ApprovalTier.TIER_3,
    ]
    confidence_idx = tier_order.index(confidence_tier)
    blast_idx = tier_order.index(max_blast_radius_tier)
    final_tier = tier_order[max(confidence_idx, blast_idx)]

    conditional_override = confidence < CONFIDENCE_THRESHOLDS["proceed_automated"]
    return final_tier, conditional_override


def evaluate_gr_003(
    recommendations: List[DomainRecommendation],
    aggregate_confidence: float,
) -> GoverningRuleEvaluation:
    """Evaluate GR-003: Confidence must be quantified."""
    all_have_confidence = all(
        hasattr(r, "confidence_score") and 0.0 <= r.confidence_score <= 1.0 for r in recommendations
    )
    if not recommendations:
        return GoverningRuleEvaluation(
            rule=GoverningRule.GR_003,
            result=GoverningRuleResult.NOT_APPLICABLE,
            rationale="No domain recommendations to evaluate.",
            blocking=False,
        )
    if all_have_confidence:
        return GoverningRuleEvaluation(
            rule=GoverningRule.GR_003,
            result=GoverningRuleResult.PASS,
            rationale=f"All {len(recommendations)} domain recommendations provide quantified confidence scores. Aggregate: {aggregate_confidence:.3f}.",
            blocking=False,
        )
    return GoverningRuleEvaluation(
        rule=GoverningRule.GR_003,
        result=GoverningRuleResult.FAIL,
        rationale="One or more domain recommendations lack quantified confidence scores.",
        blocking=True,
    )
