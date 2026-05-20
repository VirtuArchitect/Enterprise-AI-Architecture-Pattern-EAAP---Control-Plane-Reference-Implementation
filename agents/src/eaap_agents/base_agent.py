"""EAAP Domain Agent Base Class - implements all 6 mandatory structural components per EAAP-ARCH-001.

Mandatory structural components (EAAP-ARCH-001 §4):
  1. Intent Receiver          - receives delegated request from orchestrator
  2. Domain Knowledge Layer   - domain-specific reasoning and knowledge
  3. Evidence Classifier      - classifies all supporting evidence (EC-1 to EC-5)
  4. Confidence Evaluator     - quantifies recommendation confidence (GR-003)
  5. Recommendation Builder   - produces structured, typed recommendation
  6. Domain Output Interface  - returns standardised output to orchestrator
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from eaap_shared.confidence import compute_evidence_confidence, derive_lowest_evidence_class
from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.logging import get_logger
from eaap_shared.models import (
    DomainRecommendation,
    EvidenceBundle,
    EvidenceItem,
    OrchestrationRequest,
)

logger = get_logger(__name__)


class DomainAgent(ABC):
    """Abstract base class for all EAAP domain agents.

    Subclasses implement domain-specific reasoning while the base class
    enforces structural compliance with EAAP-ARCH-001.
    """

    @property
    @abstractmethod
    def domain(self) -> DomainType:
        """The domain this agent is responsible for."""

    @property
    @abstractmethod
    def agent_version(self) -> str:
        """Agent implementation version."""

    # ── 1. Intent Receiver ────────────────────────────────────────────────

    async def receive(self, request: OrchestrationRequest) -> DomainRecommendation:
        """Entry point: receives delegated request and returns typed recommendation.

        This method enforces the full EAAP-ARCH-001 structural pipeline.
        Subclasses implement the domain-specific steps only.
        """
        logger.info(
            "Domain agent received request",
            domain=self.domain.value,
            correlation_id=request.correlation_id,
        )

        # ── 2. Domain Knowledge Layer
        raw_assessment = await self._assess(request)

        # ── 3. Evidence Classifier
        evidence_items = self._classify_evidence(raw_assessment)

        # ── 4. Confidence Evaluator
        bundle = EvidenceBundle(
            domain=self.domain,
            items=evidence_items,
            aggregate_confidence=0.0,  # will be computed
            lowest_class=derive_lowest_evidence_class(evidence_items),
        )
        bundle = bundle.model_copy(
            update={"aggregate_confidence": compute_evidence_confidence(bundle)}
        )
        confidence = self._evaluate_confidence(bundle, raw_assessment)

        # ── 5. Recommendation Builder
        recommendation = self._build_recommendation(request, raw_assessment, bundle, confidence)

        # ── 6. Domain Output Interface
        logger.info(
            "Domain agent recommendation produced",
            domain=self.domain.value,
            confidence=confidence,
            blast_radius=recommendation.blast_radius.value,
            tier=recommendation.required_approval_tier.value,
        )
        return recommendation

    # ── Abstract domain-specific methods ─────────────────────────────────

    @abstractmethod
    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        """Domain-specific assessment. Returns raw assessment dict."""

    @abstractmethod
    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        """Classify all evidence items supporting this assessment (EC-1 to EC-5)."""

    @abstractmethod
    def _build_recommendation(
        self,
        request: OrchestrationRequest,
        assessment: Dict[str, Any],
        evidence: EvidenceBundle,
        confidence: float,
    ) -> DomainRecommendation:
        """Build the final typed recommendation."""

    # ── Confidence Evaluator (default implementation, overridable) ────────

    def _evaluate_confidence(
        self, evidence: EvidenceBundle, assessment: Dict[str, Any]
    ) -> float:
        """Default confidence evaluation from evidence aggregate.

        Domain agents may override this to apply domain-specific penalties.
        """
        return evidence.aggregate_confidence

    # ── Capability discovery ──────────────────────────────────────────────

    def capabilities(self) -> Dict[str, Any]:
        """Return structured capability declaration for the agent registry."""
        return {
            "domain": self.domain.value,
            "agent_version": self.agent_version,
            "eaap_arch_version": "EAAP-ARCH-001 v1.0",
            "structural_components": [
                "intent_receiver",
                "domain_knowledge_layer",
                "evidence_classifier",
                "confidence_evaluator",
                "recommendation_builder",
                "domain_output_interface",
            ],
        }
