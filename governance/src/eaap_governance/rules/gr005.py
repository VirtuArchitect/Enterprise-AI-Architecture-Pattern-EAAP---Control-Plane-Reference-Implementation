"""GR-005: Conflicts must be resolved before execution.

If conflicting domain recommendations exist, execution is blocked until
resolution is complete. The MOST_CONSERVATIVE resolution is applied by default (GR-006).
"""

from __future__ import annotations

from typing import List

from eaap_shared.enums import GoverningRule, GoverningRuleResult
from eaap_shared.models import (
    ConflictRecord,
    DomainRecommendation,
    GoverningRuleEvaluation,
    OrchestrationRequest,
)

from .base import RuleEvaluator


class GR005Evaluator(RuleEvaluator):

    def __init__(self, conflicts: List[ConflictRecord]) -> None:
        self._conflicts = conflicts

    @property
    def rule(self) -> GoverningRule:
        return GoverningRule.GR_005

    @property
    def blocking(self) -> bool:
        return True

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> GoverningRuleEvaluation:
        if not self._conflicts:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.PASS,
                rationale="No conflicts detected between domain recommendations. GR-005 satisfied.",
                blocking=False,
            )

        unresolved = [c for c in self._conflicts if c.resolved_at is None]
        if unresolved:
            domain_pairs = [
                f"[{', '.join(d.value for d in c.conflicting_domains)}]"
                for c in unresolved
            ]
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale=(
                    f"GR-005 violated: {len(unresolved)} unresolved conflict(s) between domains: "
                    + "; ".join(domain_pairs)
                    + ". Execution is blocked pending conflict resolution."
                ),
                blocking=self.blocking,
            )

        return GoverningRuleEvaluation(
            rule=self.rule,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"All {len(self._conflicts)} conflict(s) have been resolved. "
                "GR-005 satisfied."
            ),
            blocking=False,
        )
