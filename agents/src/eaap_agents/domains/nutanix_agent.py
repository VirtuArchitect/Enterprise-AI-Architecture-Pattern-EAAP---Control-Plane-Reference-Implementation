"""Nutanix Domain Agent - EAAP-ARCH-001 compliant domain agent for Nutanix/AHV environments."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import (
    DomainRecommendation,
    EvidenceBundle,
    EvidenceItem,
    OrchestrationRequest,
)

from ..base_agent import DomainAgent


class NutanixAgent(DomainAgent):
    """Nutanix/AHV domain agent.

    Provides governance-compliant assessments for Nutanix infrastructure
    including AHV hypervisor, Prism Central, Nutanix storage, and cluster operations.
    """

    @property
    def domain(self) -> DomainType:
        return DomainType.NUTANIX

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        """Nutanix-specific assessment.

        Phase 1: Returns a structured template assessment.
        Phase 2: Integrates with Prism Central API and Nutanix knowledge base.
        """
        intent_lower = request.intent.lower()

        # Classify operation type
        if any(kw in intent_lower for kw in ["vm", "virtual machine", "clone", "snapshot"]):
            op_type = "vm_operation"
            requires_write = (
                "create" in intent_lower or "clone" in intent_lower or "delete" in intent_lower
            )
        elif any(kw in intent_lower for kw in ["cluster", "node", "cvm"]):
            op_type = "cluster_operation"
            requires_write = True
        elif any(kw in intent_lower for kw in ["storage", "container", "volume"]):
            op_type = "storage_operation"
            requires_write = "create" in intent_lower or "delete" in intent_lower
        else:
            op_type = "assessment"
            requires_write = False

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "platform": "Nutanix AHV / Prism Central",
            "assessment": f"Nutanix {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify AOS version compatibility",
                "Check cluster health before proceeding",
                "Confirm CVM availability on all nodes",
                "Validate network connectivity to Prism Central",
            ],
            "risks": [
                "Storage container capacity impact"
                if op_type == "storage_operation"
                else "VM state dependency",
                "Replication and protection domain impact",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        """Classify evidence per EAAP EC-1 to EC-5 scale."""
        items: List[EvidenceItem] = []

        # EC-1: Vendor documentation reference
        items.append(
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Nutanix AOS Administration Guide (vendor documentation)",
                claim="Nutanix AHV and AOS operational procedures are vendor-documented.",
                confidence_contribution=0.85,
            )
        )

        # EC-2: Best practice from Nutanix framework
        items.append(
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="Nutanix Best Practices and Field Advisory documentation",
                claim="Pre-operation cluster health checks are a required Nutanix best practice.",
                confidence_contribution=0.80,
            )
        )

        # EC-3: General platform best practice
        items.append(
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Enterprise hypervisor operational standards",
                claim="Backup verification before storage operations is an enterprise standard.",
                confidence_contribution=0.70,
            )
        )

        return items

    def _build_recommendation(
        self,
        request: OrchestrationRequest,
        assessment: Dict[str, Any],
        evidence: EvidenceBundle,
        confidence: float,
    ) -> DomainRecommendation:
        requires_write = assessment.get("requires_write", False)

        approval_tier = ApprovalTier.TIER_1 if requires_write else ApprovalTier.TIER_0
        blast = BlastRadius.DOMAIN if requires_write else BlastRadius.NONE

        rollback_steps = []
        if requires_write:
            rollback_steps = [
                "1. Capture pre-operation snapshot of affected VMs/volumes",
                "2. Document current cluster health state",
                "3. Verify Prism Central backup is current",
                "4. If rollback required: restore from snapshot via Prism Central",
                "5. Validate cluster health post-rollback",
                "6. Notify operations team of rollback event",
            ]

        considerations_text = "\n".join(f"  - {c}" for c in assessment.get("considerations", []))

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Nutanix] {assessment['assessment']}\n\n"
                f"Operational considerations:\n{considerations_text}"
            ),
            rationale=(
                f"Assessment based on Nutanix AOS/AHV operational standards. "
                f"Operation type: {assessment['op_type']}. "
                f"Write access required: {requires_write}."
            ),
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=approval_tier,
            blast_radius=blast,
            preconditions=assessment.get("considerations", []),
            rollback_steps=rollback_steps,
            contraindications=[
                "Do not proceed if cluster health is degraded",
                "Do not proceed if any node is in maintenance mode unless intended",
                "Do not proceed during active backup windows",
            ],
        )
