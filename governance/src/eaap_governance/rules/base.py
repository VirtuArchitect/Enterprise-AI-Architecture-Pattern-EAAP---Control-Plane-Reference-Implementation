"""Base class for all governing rule evaluators."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from eaap_shared.enums import GoverningRule
from eaap_shared.models import DomainRecommendation, GoverningRuleEvaluation, OrchestrationRequest


class RuleEvaluator(ABC):
    """Abstract base for a single governing rule evaluator."""

    @property
    @abstractmethod
    def rule(self) -> GoverningRule:
        """The governing rule this evaluator implements."""

    @property
    @abstractmethod
    def blocking(self) -> bool:
        """If True, a FAIL result blocks execution."""

    @abstractmethod
    def evaluate(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> GoverningRuleEvaluation:
        """Evaluate the governing rule and return a structured result."""
