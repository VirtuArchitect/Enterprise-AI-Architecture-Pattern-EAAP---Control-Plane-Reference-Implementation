"""EAAP Governance Engine - Central rule orchestration and verdict production.

Evaluates all governing rules (GR-001 to GR-011) for every request.
Produces a single GovernanceDecision with PROCEED / ESCALATE / BLOCK verdict.

Architecture: EAAP-ARCH-003 §4 (Orchestration Decision Model)
             EAAP-DEF-001-AMD-001 v1.3 (GR-011, Trust Boundary Model)
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import List, Optional

from eaap_shared.confidence import (
    aggregate_domain_confidences,
    evaluate_gr_003,
    required_approval_tier_from_confidence,
)
from eaap_shared.enums import (
    ApprovalTier,
    BlastRadius,
    GovernanceVerdict,
    GoverningRule,
    GoverningRuleResult,
)
from eaap_shared.models import (
    ConflictRecord,
    DomainRecommendation,
    ExecutionToken,
    GovernanceDecision,
    GoverningRuleEvaluation,
    OrchestrationRequest,
    RollbackPlan,
)

from .rules.gr001 import GR001Evaluator
from .rules.gr002 import GR002Evaluator
from .rules.gr005 import GR005Evaluator
from .rules.gr007 import GR007Evaluator
from .rules.gr009 import GR009Evaluator

logger = logging.getLogger(__name__)

# Blast radius → minimum approval tier mapping
BLAST_RADIUS_TIERS: dict[BlastRadius, ApprovalTier] = {
    BlastRadius.NONE: ApprovalTier.TIER_0,
    BlastRadius.MINIMAL: ApprovalTier.TIER_0,
    BlastRadius.LOCAL: ApprovalTier.TIER_1,
    BlastRadius.DOMAIN: ApprovalTier.TIER_2,
    BlastRadius.CROSS_DOMAIN: ApprovalTier.TIER_3,
    BlastRadius.PLATFORM: ApprovalTier.TIER_3,
}

# Hard-block confidence threshold (below this → BLOCK regardless)
HARD_BLOCK_THRESHOLD = 0.40


class GovernanceEngine:
    """Evaluates all EAAP governing rules and produces a binding governance verdict.

    Usage:
        engine = GovernanceEngine()
        decision = engine.evaluate(request, recommendations, conflicts, rollback_plan, token)
    """

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
        conflicts: Optional[List[ConflictRecord]] = None,
        rollback_plan: Optional[RollbackPlan] = None,
        execution_token: Optional[ExecutionToken] = None,
    ) -> GovernanceDecision:
        """Run all governing rules and produce a binding GovernanceDecision."""

        conflicts = conflicts or []
        evaluations: List[GoverningRuleEvaluation] = []

        # ── GR-001: Governance before action ──────────────────────────────
        evaluations.append(GR001Evaluator().evaluate(request, recommendations))

        # ── GR-002: Evidence must be classified ───────────────────────────
        evaluations.append(GR002Evaluator().evaluate(request, recommendations))

        # ── GR-003: Confidence must be quantified ─────────────────────────
        aggregate_confidence = aggregate_domain_confidences(recommendations)
        evaluations.append(evaluate_gr_003(recommendations, aggregate_confidence))

        # ── GR-004: Human approval required above threshold ───────────────
        max_blast = self._max_blast_radius(recommendations)
        min_blast_tier = BLAST_RADIUS_TIERS.get(max_blast, ApprovalTier.TIER_3)
        required_tier, conditional_override = required_approval_tier_from_confidence(
            aggregate_confidence, min_blast_tier
        )
        evaluations.append(self._evaluate_gr004(required_tier, request))

        # ── GR-005: Conflicts resolved before execution ────────────────────
        evaluations.append(GR005Evaluator(conflicts).evaluate(request, recommendations))

        # ── GR-006: Conservative path when uncertainty exists ─────────────
        evaluations.append(self._evaluate_gr006(aggregate_confidence, recommendations))

        # ── GR-007: Automation Gateway sole execution interface ────────────
        evaluations.append(
            GR007Evaluator(execution_token).evaluate(request, recommendations)
        )

        # ── GR-008: Immutable audit trail ─────────────────────────────────
        evaluations.append(self._evaluate_gr008(request))

        # ── GR-009: Rollback plan required before execution ────────────────
        evaluations.append(
            GR009Evaluator(rollback_plan).evaluate(request, recommendations)
        )

        # ── GR-010: Domain isolation ──────────────────────────────────────
        evaluations.append(self._evaluate_gr010(recommendations))

        # ── GR-011: Accountability domains named before deployment ─────────
        evaluations.append(self._evaluate_gr011(request))

        # ── Determine verdict ─────────────────────────────────────────────
        blocking_rules = [
            e.rule for e in evaluations
            if e.result == GoverningRuleResult.FAIL and e.blocking
        ]
        warnings = [
            f"{e.rule.value}: {e.rationale}"
            for e in evaluations
            if e.result == GoverningRuleResult.WARNING
        ]

        verdict, rationale = self._determine_verdict(
            blocking_rules=blocking_rules,
            aggregate_confidence=aggregate_confidence,
            conditional_override=conditional_override,
            required_tier=required_tier,
        )

        threshold_met = aggregate_confidence >= HARD_BLOCK_THRESHOLD

        return GovernanceDecision(
            correlation_id=request.correlation_id,
            verdict=verdict,
            rule_evaluations=evaluations,
            blocking_rules=blocking_rules,
            warnings=warnings,
            aggregate_confidence=aggregate_confidence,
            confidence_threshold_met=threshold_met,
            required_approval_tier=required_tier,
            rationale=rationale,
            conditional_override_applicable=conditional_override,
        )

    # ── Private helpers ───────────────────────────────────────────────────

    def _determine_verdict(
        self,
        blocking_rules: List[GoverningRule],
        aggregate_confidence: float,
        conditional_override: bool,
        required_tier: ApprovalTier,
    ) -> tuple[GovernanceVerdict, str]:
        if blocking_rules:
            rules_str = ", ".join(r.value for r in blocking_rules)
            return (
                GovernanceVerdict.BLOCK,
                f"BLOCKED by governing rule(s): {rules_str}. "
                "All blocking violations must be resolved before this request can proceed.",
            )

        if aggregate_confidence < HARD_BLOCK_THRESHOLD:
            return (
                GovernanceVerdict.BLOCK,
                f"BLOCKED: aggregate confidence {aggregate_confidence:.3f} is below the "
                f"hard-block threshold ({HARD_BLOCK_THRESHOLD}). "
                "Insufficient evidence to proceed under any approval tier.",
            )

        if conditional_override or required_tier in (ApprovalTier.TIER_2, ApprovalTier.TIER_3):
            tier_label = required_tier.value
            override_note = " Conditional Override escalation path is active." if conditional_override else ""
            return (
                GovernanceVerdict.ESCALATE,
                f"ESCALATE to {tier_label}: confidence {aggregate_confidence:.3f} requires "
                f"human approval before execution.{override_note}",
            )

        return (
            GovernanceVerdict.PROCEED,
            f"PROCEED: all governing rules satisfied. "
            f"Confidence {aggregate_confidence:.3f} meets threshold for {required_tier.value} tier.",
        )

    def _max_blast_radius(
        self, recommendations: List[DomainRecommendation]
    ) -> BlastRadius:
        if not recommendations:
            return BlastRadius.NONE
        order = [
            BlastRadius.NONE,
            BlastRadius.MINIMAL,
            BlastRadius.LOCAL,
            BlastRadius.DOMAIN,
            BlastRadius.CROSS_DOMAIN,
            BlastRadius.PLATFORM,
        ]
        max_idx = max(order.index(r.blast_radius) for r in recommendations)
        return order[max_idx]

    def _evaluate_gr004(
        self, required_tier: ApprovalTier, request: OrchestrationRequest
    ) -> GoverningRuleEvaluation:
        """GR-004: Human approval required above threshold."""
        if required_tier == ApprovalTier.TIER_0:
            return GoverningRuleEvaluation(
                rule=GoverningRule.GR_004,
                result=GoverningRuleResult.PASS,
                rationale="Tier 0: fully automated path. No human approval required.",
                blocking=False,
            )
        return GoverningRuleEvaluation(
            rule=GoverningRule.GR_004,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"{required_tier.value} approval required before execution. "
                "Approval workflow will be initiated by the orchestrator."
            ),
            blocking=False,
        )

    def _evaluate_gr006(
        self,
        confidence: float,
        recommendations: List[DomainRecommendation],
    ) -> GoverningRuleEvaluation:
        """GR-006: Conservative path when uncertainty exists."""
        low_confidence_domains = [
            r.domain.value for r in recommendations if r.confidence_score < 0.70
        ]
        if low_confidence_domains:
            return GoverningRuleEvaluation(
                rule=GoverningRule.GR_006,
                result=GoverningRuleResult.WARNING,
                rationale=(
                    f"Conservative path (GR-006): domain(s) {low_confidence_domains} "
                    "have confidence < 0.70. Most conservative recommendation will be applied "
                    "or escalation triggered."
                ),
                blocking=False,
            )
        return GoverningRuleEvaluation(
            rule=GoverningRule.GR_006,
            result=GoverningRuleResult.PASS,
            rationale="All domain confidence scores >= 0.70. Conservative path not required.",
            blocking=False,
        )

    def _evaluate_gr008(self, request: OrchestrationRequest) -> GoverningRuleEvaluation:
        """GR-008: Immutable audit trail required.

        Evaluated structurally - the audit service is responsible for writing events.
        This rule confirms the correlation ID exists for trace linkage.
        """
        if not request.correlation_id:
            return GoverningRuleEvaluation(
                rule=GoverningRule.GR_008,
                result=GoverningRuleResult.FAIL,
                rationale="No correlation ID - audit trail cannot be linked. GR-008 violated.",
                blocking=True,
            )
        return GoverningRuleEvaluation(
            rule=GoverningRule.GR_008,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"Audit trail correlation ID present: {request.correlation_id}. "
                "Audit service will record all events under this identifier."
            ),
            blocking=False,
        )

    def _evaluate_gr010(
        self, recommendations: List[DomainRecommendation]
    ) -> GoverningRuleEvaluation:
        """GR-010: Domain isolation - no cross-domain contamination."""
        domain_counts: dict[str, int] = {}
        for rec in recommendations:
            domain_counts[rec.domain.value] = domain_counts.get(rec.domain.value, 0) + 1

        duplicates = {d: c for d, c in domain_counts.items() if c > 1}
        if duplicates:
            return GoverningRuleEvaluation(
                rule=GoverningRule.GR_010,
                result=GoverningRuleResult.WARNING,
                rationale=(
                    f"Multiple recommendations from same domain(s): {duplicates}. "
                    "Domain isolation may be compromised - verify agent boundaries."
                ),
                blocking=False,
            )
        return GoverningRuleEvaluation(
            rule=GoverningRule.GR_010,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"Each domain contributes exactly one recommendation. "
                "Domain isolation maintained per GR-010."
            ),
            blocking=False,
        )

    def _evaluate_gr011(self, request: OrchestrationRequest) -> GoverningRuleEvaluation:
        """GR-011: Accountability domains must be named before deployment.

        At runtime, GR-011 validates the tenant context contains accountability
        domain ownership records (D1/D2/D3 from Trust Boundary Model).
        """
        accountability_present = bool(
            request.context.get("accountability_d2_owner")
        )
        if not accountability_present:
            return GoverningRuleEvaluation(
                rule=GoverningRule.GR_011,
                result=GoverningRuleResult.WARNING,
                rationale=(
                    "GR-011: Deployment accountability domains (D2: Deployment Risk owner) "
                    "not present in request context. This is required before production deployment. "
                    "Proceeding for pre-deployment evaluation."
                ),
                blocking=False,
            )
        return GoverningRuleEvaluation(
            rule=GoverningRule.GR_011,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"GR-011: Accountability domain ownership confirmed. "
                f"D2 owner: {request.context['accountability_d2_owner']}."
            ),
            blocking=False,
        )
