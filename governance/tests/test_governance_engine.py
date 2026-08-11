"""Tests for the EAAP Governance Engine.

Covers:
- All 11 governing rules (GR-001 to GR-011)
- Verdict determination logic
- Confidence threshold gating
- Conditional Override escalation
- Conflict handling
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_governance.engine import GovernanceEngine
from eaap_shared.enums import (
    ApprovalTier,
    BlastRadius,
    DomainType,
    EvidenceClass,
    GovernanceVerdict,
    GoverningRule,
    GoverningRuleResult,
)
from eaap_shared.models import (
    ConflictRecord,
    DomainRecommendation,
    EvidenceBundle,
    EvidenceItem,
    OrchestrationRequest,
    RollbackPlan,
)

# ── Test fixtures ─────────────────────────────────────────────────────────


def make_request(**kwargs) -> OrchestrationRequest:
    defaults = dict(
        submitted_by="test-user@enterprise.com",
        tenant_id="tenant-test-001",
        intent="Assess Nutanix cluster expansion",
        context={"accountability_d2_owner": "platform-ops"},
    )
    defaults.update(kwargs)
    return OrchestrationRequest(**defaults)


def make_evidence(cls: EvidenceClass = EvidenceClass.VENDOR_SUPPORTED) -> EvidenceBundle:
    item = EvidenceItem(
        evidence_class=cls,
        source="Test source",
        claim="Test claim",
        confidence_contribution=0.8,
    )
    return EvidenceBundle(
        domain=DomainType.NUTANIX,
        items=[item],
        aggregate_confidence=0.85,
        lowest_class=cls,
    )


def make_recommendation(
    confidence: float = 0.85,
    blast: BlastRadius = BlastRadius.LOCAL,
    tier: ApprovalTier = ApprovalTier.TIER_0,
    evidence_class: EvidenceClass = EvidenceClass.VENDOR_SUPPORTED,
    with_rollback: bool = True,
) -> DomainRecommendation:
    return DomainRecommendation(
        domain=DomainType.NUTANIX,
        correlation_id="test-correlation-001",
        recommendation="Test recommendation",
        rationale="Test rationale",
        confidence_score=confidence,
        evidence=make_evidence(evidence_class),
        required_approval_tier=tier,
        blast_radius=blast,
        rollback_steps=["step 1", "step 2"] if with_rollback else [],
    )


# ── GR-001 Tests ──────────────────────────────────────────────────────────


class TestGR001:
    def test_passes_with_valid_request(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(request, [make_recommendation()])
        gr001 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_001)
        assert gr001.result == GoverningRuleResult.PASS

    def test_fails_without_submitter(self):
        engine = GovernanceEngine()
        request = make_request(submitted_by="")
        result = engine.evaluate(request, [make_recommendation()])
        gr001 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_001)
        assert gr001.result == GoverningRuleResult.FAIL
        assert GoverningRule.GR_001 in result.blocking_rules
        assert result.verdict == GovernanceVerdict.BLOCK

    def test_fails_without_tenant(self):
        engine = GovernanceEngine()
        request = make_request(tenant_id="")
        result = engine.evaluate(request, [make_recommendation()])
        gr001 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_001)
        assert gr001.result == GoverningRuleResult.FAIL


# ── GR-002 Tests ──────────────────────────────────────────────────────────


class TestGR002:
    def test_passes_with_classified_evidence(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(request, [make_recommendation()])
        gr002 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_002)
        assert gr002.result == GoverningRuleResult.PASS

    def test_warning_with_assumption_only(self):
        engine = GovernanceEngine()
        request = make_request()
        rec = make_recommendation(evidence_class=EvidenceClass.ASSUMPTION)
        result = engine.evaluate(request, [rec])
        gr002 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_002)
        assert gr002.result == GoverningRuleResult.WARNING
        # WARNING does not block
        assert GoverningRule.GR_002 not in result.blocking_rules

    def test_not_applicable_without_recommendations(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(request, [])
        gr002 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_002)
        assert gr002.result == GoverningRuleResult.NOT_APPLICABLE


# ── GR-003 Tests ──────────────────────────────────────────────────────────


class TestGR003:
    def test_passes_with_confidence_scores(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(request, [make_recommendation(confidence=0.85)])
        gr003 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_003)
        assert gr003.result == GoverningRuleResult.PASS


# ── GR-005 Tests ──────────────────────────────────────────────────────────


class TestGR005:
    def test_passes_with_no_conflicts(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(request, [make_recommendation()], conflicts=[])
        gr005 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_005)
        assert gr005.result == GoverningRuleResult.PASS

    def test_fails_with_unresolved_conflict(self):
        engine = GovernanceEngine()
        request = make_request()
        conflict = ConflictRecord(
            correlation_id="test-correlation-001",
            conflicting_domains=[DomainType.NUTANIX, DomainType.VMWARE],
            conflict_description="Blast radius disagreement",
            conflict_severity=0.7,
            resolution_strategy="MOST_CONSERVATIVE",
        )
        result = engine.evaluate(request, [make_recommendation()], conflicts=[conflict])
        gr005 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_005)
        assert gr005.result == GoverningRuleResult.FAIL
        assert GoverningRule.GR_005 in result.blocking_rules
        assert result.verdict == GovernanceVerdict.BLOCK


# ── GR-009 Tests ──────────────────────────────────────────────────────────


class TestGR009:
    def test_passes_with_rollback_plan(self):
        engine = GovernanceEngine()
        request = make_request()
        plan = RollbackPlan(
            correlation_id="test-correlation-001",
            created_by="test-user",
            target_domain=DomainType.NUTANIX,
            target_resources=["cluster-01"],
            rollback_steps=["step 1", "step 2"],
        )
        result = engine.evaluate(
            request, [make_recommendation(with_rollback=True)], rollback_plan=plan
        )
        gr009 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_009)
        assert gr009.result == GoverningRuleResult.PASS

    def test_passes_when_no_execution_needed(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(request, [make_recommendation(with_rollback=False)])
        gr009 = next(e for e in result.rule_evaluations if e.rule == GoverningRule.GR_009)
        assert gr009.result == GoverningRuleResult.PASS


# ── Verdict Logic Tests ───────────────────────────────────────────────────


class TestVerdictLogic:
    def test_proceed_with_high_confidence(self):
        # with_rollback=False: advisory/read-only request, no GR-009 trigger
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(
            request, [make_recommendation(confidence=0.90, with_rollback=False)]
        )
        assert result.verdict == GovernanceVerdict.PROCEED

    def test_escalate_with_medium_confidence(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(
            request, [make_recommendation(confidence=0.65, with_rollback=False)]
        )
        assert result.verdict == GovernanceVerdict.ESCALATE

    def test_block_below_hard_threshold(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(
            request, [make_recommendation(confidence=0.35, with_rollback=False)]
        )
        assert result.verdict == GovernanceVerdict.BLOCK

    def test_escalate_due_to_blast_radius(self):
        engine = GovernanceEngine()
        request = make_request()
        # High confidence but PLATFORM blast radius → T3 approval required → ESCALATE
        rec = make_recommendation(confidence=0.90, blast=BlastRadius.PLATFORM, with_rollback=False)
        result = engine.evaluate(request, [rec])
        assert result.verdict == GovernanceVerdict.ESCALATE
        assert result.required_approval_tier == ApprovalTier.TIER_3

    def test_gr009_blocks_when_rollback_steps_without_plan(self):
        """GR-009: recommendation with rollback steps but no plan provided → BLOCK."""
        engine = GovernanceEngine()
        request = make_request()
        # with_rollback=True simulates an execution-phase recommendation
        result = engine.evaluate(
            request, [make_recommendation(confidence=0.90, with_rollback=True)]
        )
        assert result.verdict == GovernanceVerdict.BLOCK
        assert GoverningRule.GR_009 in result.blocking_rules

    def test_block_propagates_from_gr001(self):
        engine = GovernanceEngine()
        request = make_request(submitted_by="")  # GR-001 failure
        result = engine.evaluate(request, [make_recommendation(confidence=0.90)])
        assert result.verdict == GovernanceVerdict.BLOCK
        assert GoverningRule.GR_001 in result.blocking_rules

    def test_all_11_rules_evaluated(self):
        engine = GovernanceEngine()
        request = make_request()
        result = engine.evaluate(request, [make_recommendation()])
        evaluated_rules = {e.rule for e in result.rule_evaluations}
        expected_rules = set(GoverningRule)
        assert evaluated_rules == expected_rules, (
            f"Missing rules: {expected_rules - evaluated_rules}"
        )

    def test_conditional_override_on_low_confidence(self):
        engine = GovernanceEngine()
        request = make_request()
        # Confidence 0.45 - above hard block but triggers conditional override
        result = engine.evaluate(request, [make_recommendation(confidence=0.45)])
        assert result.conditional_override_applicable is True
