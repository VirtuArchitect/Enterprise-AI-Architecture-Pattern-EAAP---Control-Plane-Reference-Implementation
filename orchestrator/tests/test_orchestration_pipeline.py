"""Tests for orchestration pipeline governance handoff."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "governance" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_orchestrator.pipelines.orchestration_pipeline import OrchestrationPipeline
from eaap_shared.enums import DomainType, GoverningRule, GoverningRuleResult, OrchestrationDecision
from eaap_shared.models import OrchestrationRequest


class TestOrchestrationPipeline:

    def test_stub_execution_recommendation_has_rollback_plan_for_governance(self):
        pipeline = OrchestrationPipeline()
        request = OrchestrationRequest(
            submitted_by="operator@enterprise.com",
            tenant_id="tenant-test-001",
            intent="Assess Nutanix cluster expansion",
            requested_domains=[DomainType.NUTANIX],
            context={
                "accountability_d2_owner": "platform-ops",
                "maintenance_window": "Saturday 02:00-06:00 UTC",
            },
        )

        response = asyncio.run(pipeline.execute(request))

        gr009 = next(
            evaluation
            for evaluation in response.governance.rule_evaluations
            if evaluation.rule == GoverningRule.GR_009
        )
        assert gr009.result == GoverningRuleResult.PASS
        assert response.decision != OrchestrationDecision.BLOCK_GOVERNANCE
        assert response.decision == OrchestrationDecision.PROCEED_WITH_APPROVAL
        assert response.summary_for_approver is not None
