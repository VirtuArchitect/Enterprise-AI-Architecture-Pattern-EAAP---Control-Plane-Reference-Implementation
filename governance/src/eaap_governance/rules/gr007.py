"""GR-007: Automation Gateway is the sole execution interface.

The AI layer must never directly touch infrastructure. All execution must flow
through the Automation Gateway with a valid, approved execution token.
"""

from __future__ import annotations

from typing import List, Optional

from eaap_shared.enums import GoverningRule, GoverningRuleResult
from eaap_shared.models import (
    DomainRecommendation,
    ExecutionToken,
    GoverningRuleEvaluation,
    OrchestrationRequest,
)

from .base import RuleEvaluator


class GR007Evaluator(RuleEvaluator):
    """GR-007 enforcement: validates that any execution request routes through the gateway."""

    def __init__(self, execution_token: Optional[ExecutionToken] = None) -> None:
        self._token = execution_token

    @property
    def rule(self) -> GoverningRule:
        return GoverningRule.GR_007

    @property
    def blocking(self) -> bool:
        return True

    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> GoverningRuleEvaluation:
        # If no execution is being requested, GR-007 is satisfied (read/plan only)
        if self._token is None:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.PASS,
                rationale=(
                    "No execution token present; this is a planning/advisory request only. "
                    "GR-007 satisfied - no direct infrastructure access is occurring."
                ),
                blocking=False,
            )

        # Validate gateway token properties
        if not self._token.allowed_actions:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale=(
                    f"Execution token '{self._token.token_id}' has an empty allowed_actions list. "
                    "Deny-by-default: no actions are permitted without an explicit allowlist. GR-007 violated."
                ),
                blocking=self.blocking,
            )

        if not self._token.rollback_plan_id:
            return GoverningRuleEvaluation(
                rule=self.rule,
                result=GoverningRuleResult.FAIL,
                rationale=(
                    f"Execution token '{self._token.token_id}' lacks a rollback_plan_id. "
                    "GR-007 and GR-009 require rollback plans before gateway execution."
                ),
                blocking=self.blocking,
            )

        return GoverningRuleEvaluation(
            rule=self.rule,
            result=GoverningRuleResult.PASS,
            rationale=(
                f"Execution token '{self._token.token_id}' is present with "
                f"{len(self._token.allowed_actions)} permitted action(s) on domain "
                f"'{self._token.target_domain.value}'. "
                "Automation Gateway is the sole execution interface - GR-007 satisfied."
            ),
            blocking=False,
        )
