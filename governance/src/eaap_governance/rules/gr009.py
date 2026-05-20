"""GR-009: Rollback plan required before execution.

A validated rollback plan must exist and be referenced in the execution token
before any infrastructure-modifying action is approved.
"""

from __future__ import annotations

from typing import List, Optional

from eaap_shared.enums import GoverningRule, GoverningRuleResult
from eaap_shared.models import (
    DomainRecommendation,
    GoverningRuleEvaluation,
    OrchestrationRequest,
    RollbackPlan,
)

from .base import RuleEvaluator


class GR009Evaluator(RuleEvaluator):

    def __init__(self, rollback_plan: Optional[RollbackPlan] = None) -> None:
        self._plan = rollback_plan

    @property
    def rule(self) -> GoverningRule:
        return GoverningRule.GR_009

    @property
    def blocking(self) -> bool:
        return True

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> GoverningRuleEvaluation:
        # Check if any recommendation requires rollback (non-read-only actions)
        execution_required = any(
            rec.rollback_steps for rec in recommendations
        )

        if not execution_required:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.PASS,
                rationale=(
                    "No recommendations require execution-phase changes. "
                    "GR-009 rollback requirement not triggered."
                ),
                blocking=False,
            )

        if self._plan is None:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale=(
                    "GR-009 violated: recommendations include execution-phase changes "
                    "but no rollback plan has been provided. Execution is blocked."
                ),
                blocking=self.blocking,
            )

        if not self._plan.rollback_steps:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale=(
                    f"GR-009 violated: rollback plan '{self._plan.plan_id}' exists but "
                    "contains no rollback steps. An empty rollback plan is invalid."
                ),
                blocking=self.blocking,
            )

        return GoverningRuleEvaluation(
            rule=self.rule,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"Rollback plan '{self._plan.plan_id}' is present with "
                f"{len(self._plan.rollback_steps)} step(s) for domain "
                f"'{self._plan.target_domain.value}'. GR-009 satisfied."
            ),
            blocking=False,
        )
