"""Tests for configurable policy packs."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_policy.policies import POLICY_PACKS, PolicyEngine  # noqa: E402
from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass  # noqa: E402
from eaap_shared.models import (  # noqa: E402
    DomainRecommendation,
    EvidenceBundle,
    OrchestrationRequest,
)


def make_request(**kwargs) -> OrchestrationRequest:
    defaults = {
        "submitted_by": "operator@example.com",
        "tenant_id": "tenant-a",
        "intent": "Change production cluster",
        "context": {"environment": "production", "maintenance_window": "Sat 02:00 UTC"},
        "requested_domains": [DomainType.NUTANIX],
    }
    defaults.update(kwargs)
    return OrchestrationRequest(**defaults)


def make_recommendation() -> DomainRecommendation:
    return DomainRecommendation(
        domain=DomainType.NUTANIX,
        correlation_id="policy-pack-test",
        timestamp=datetime.now(timezone.utc),
        recommendation="Execute governed production change",
        rationale="Test recommendation",
        confidence_score=0.9,
        evidence=EvidenceBundle(
            domain=DomainType.NUTANIX,
            items=[],
            aggregate_confidence=0.9,
            lowest_class=EvidenceClass.BEST_PRACTICE,
        ),
        required_approval_tier=ApprovalTier.TIER_2,
        blast_radius=BlastRadius.LOCAL,
        rollback_steps=["Undo change"],
    )


def test_strict_policy_pack_blocks_missing_change_request() -> None:
    engine = PolicyEngine(policy_pack=POLICY_PACKS["strict"])

    violations = engine.evaluate(make_request(), [make_recommendation()])

    assert any(v.policy_id == "POL-003" and v.blocking for v in violations)
    assert engine.has_blocking_violations(violations)


def test_autopilot_policy_pack_omits_change_request_warning() -> None:
    engine = PolicyEngine(policy_pack=POLICY_PACKS["autopilot"])

    violations = engine.evaluate(make_request(), [make_recommendation()])

    assert all(v.policy_id != "POL-003" for v in violations)
