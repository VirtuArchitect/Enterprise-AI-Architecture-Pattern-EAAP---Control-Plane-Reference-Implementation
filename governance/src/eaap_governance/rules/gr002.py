"""GR-002: Evidence must be classified.

All recommendations must carry classified evidence. Unclassified or missing
evidence is treated as EC-5 (Assumption) and triggers an escalation warning.
"""

from __future__ import annotations

from typing import List

from eaap_shared.enums import EvidenceClass, GoverningRule, GoverningRuleResult
from eaap_shared.models import DomainRecommendation, GoverningRuleEvaluation, OrchestrationRequest

from .base import RuleEvaluator


class GR002Evaluator(RuleEvaluator):

    @property
    def rule(self) -> GoverningRule:
        return GoverningRule.GR_002

    @property
    def blocking(self) -> bool:
        return True

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> GoverningRuleEvaluation:
        if not recommendations:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.NOT_APPLICABLE,
                rationale="No domain recommendations present; evidence classification not applicable.",
                blocking=False,
            )

        violations: List[str] = []
        assumption_only: List[str] = []

        for rec in recommendations:
            if not rec.evidence or not rec.evidence.items:
                violations.append(
                    f"Domain '{rec.domain.value}' recommendation '{rec.recommendation_id}' "
                    "contains no evidence items."
                )
                continue

            for item in rec.evidence.items:
                if item.evidence_class is None:
                    violations.append(
                        f"Domain '{rec.domain.value}': evidence item '{item.evidence_id}' "
                        "has no evidence class assigned."
                    )

            if rec.evidence.lowest_class == EvidenceClass.ASSUMPTION:
                assumption_only.append(rec.domain.value)

        if violations:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale=(
                    f"GR-002 violated: {len(violations)} evidence classification failure(s). "
                    + "; ".join(violations)
                ),
                blocking=self.blocking,
            )

        if assumption_only:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.WARNING,
                rationale=(
                    f"All evidence is classified (GR-002 PASS), but domain(s) "
                    f"{assumption_only} rely solely on EC-5 (Assumption) evidence. "
                    "Conditional Override escalation may apply."
                ),
                blocking=False,
            )

        return GoverningRuleEvaluation(
            rule=self.rule,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"All {len(recommendations)} domain recommendations carry classified evidence. "
                "GR-002 satisfied."
            ),
            blocking=False,
        )
