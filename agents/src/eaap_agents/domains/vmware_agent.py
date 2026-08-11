"""VMware Domain Agent - vSphere, vCenter, ESXi, vSAN, NSX environments."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import (
    DomainRecommendation,
    EvidenceItem,
    OrchestrationRequest,
)

from ..base_agent import DomainAgent


class VMwareAgent(DomainAgent):
    @property
    def domain(self) -> DomainType:
        return DomainType.VMWARE

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["vsan", "storage", "datastore"]):
            op_type = "storage_operation"
            requires_write = "expand" in intent or "migrate" in intent or "delete" in intent
        elif any(k in intent for k in ["vcenter", "cluster", "ha", "drs"]):
            op_type = "cluster_operation"
            requires_write = True
        elif any(k in intent for k in ["vm", "virtual machine", "snapshot", "clone"]):
            op_type = "vm_operation"
            requires_write = "create" in intent or "delete" in intent or "migrate" in intent
        elif any(k in intent for k in ["nsx", "network", "segment", "firewall"]):
            op_type = "network_operation"
            requires_write = "create" in intent or "modify" in intent
        else:
            op_type = "assessment"
            requires_write = False

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "platform": "VMware vSphere / vCenter",
            "assessment": f"VMware {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify vCenter connectivity and credentials",
                "Check cluster HA/DRS configuration before changes",
                "Confirm vSAN health if storage operation",
                "Review snapshot consolidation state",
                "Verify NSX-T fabric health if network operation",
            ],
            "risks": [
                "HA failover impact during cluster operations",
                "DRS rebalancing may trigger unexpected VM migrations",
                "vSAN resync overhead on storage changes",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="VMware vSphere Documentation (docs.vmware.com)",
                claim="VMware vSphere operational procedures are fully vendor-documented.",
                confidence_contribution=0.90,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="VMware Validated Design (VVD) and Best Practices",
                claim="Pre-change cluster health checks are mandated in VMware Validated Designs.",
                confidence_contribution=0.85,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="VMware vSphere Hardening Guide",
                claim="Backup and snapshot verification before configuration changes is required.",
                confidence_contribution=0.75,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        tier = ApprovalTier.TIER_1 if requires_write else ApprovalTier.TIER_0
        blast = (
            BlastRadius.DOMAIN
            if assessment["op_type"] == "cluster_operation"
            else (BlastRadius.LOCAL if requires_write else BlastRadius.NONE)
        )
        rollback = (
            [
                "1. Create VM/datastore snapshots before operation",
                "2. Document current DRS/HA configuration",
                "3. Export vCenter configuration backup",
                "4. Rollback: revert snapshots or restore vCenter backup",
                "5. Verify cluster health post-rollback",
            ]
            if requires_write
            else []
        )

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[VMware] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"VMware vSphere operational assessment. Op: {assessment['op_type']}. Write: {requires_write}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not proceed if vCenter is unavailable",
                "Do not proceed during active vSAN rebalancing",
                "Do not proceed if HA admission control would be violated",
            ],
        )
