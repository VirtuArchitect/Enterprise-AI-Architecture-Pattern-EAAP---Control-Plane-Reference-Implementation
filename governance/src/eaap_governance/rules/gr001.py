"""GR-001: Governance before action.

Every request must pass through governance evaluation before any execution
is permitted. Governance cannot be bypassed, deferred, or skipped.
"""

from __future__ import annotations

from typing import List

from eaap_shared.enums import GoverningRule, GoverningRuleResult
from eaap_shared.models import DomainRecommendation, GoverningRuleEvaluation, OrchestrationRequest

from .base import RuleEvaluator


class GR001Evaluator(RuleEvaluator):
    """GR-001: Governance before action.

    This rule evaluates that the request has traversed the governance pipeline.
    Its presence in the evaluation stack IS the enforcement mechanism - if this
    evaluator is called, governance is occurring.
    """

    @property
    def rule(self) -> GoverningRule:
        return GoverningRule.GR_001

    @property
    def blocking(self) -> bool:
        return True

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> GoverningRuleEvaluation:
        # The invocation of this evaluator IS the governance gate.
        # A FAIL here means the request lacks a governance context (e.g. internal bypass attempt).
        if not request.correlation_id:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale="Request lacks a correlation ID - cannot be traced through governance pipeline.",
                blocking=self.blocking,
            )

        if not request.submitted_by:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale="Request has no authenticated submitter identity - governance traceability violated.",
                blocking=self.blocking,
            )

        if not request.tenant_id:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale="Request has no tenant identifier - tenant isolation cannot be enforced.",
                blocking=self.blocking,
            )

        return GoverningRuleEvaluation(
            rule=self.rule,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"Governance gate active. Request '{request.request_id}' "
                f"submitted by '{request.submitted_by}' in tenant '{request.tenant_id}' "
                f"is undergoing governance evaluation. Correlation ID: {request.correlation_id}."
            ),
            blocking=self.blocking,
        )
