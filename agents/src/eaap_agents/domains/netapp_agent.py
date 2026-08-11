"""NetApp Domain Agent - ONTAP, SAN, NAS, SnapMirror, FlexVol environments."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import (
    DomainRecommendation,
    EvidenceItem,
    OrchestrationRequest,
)

from ..base_agent import DomainAgent


class NetAppAgent(DomainAgent):
    @property
    def domain(self) -> DomainType:
        return DomainType.NETAPP

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["snapmirror", "replication", "dr", "disaster"]):
            op_type = "replication_operation"
            requires_write = "break" in intent or "resync" in intent or "update" in intent
        elif any(k in intent for k in ["volume", "flexvol", "qtree", "quota"]):
            op_type = "volume_operation"
            requires_write = (
                "create" in intent or "delete" in intent or "resize" in intent or "move" in intent
            )
        elif any(k in intent for k in ["aggregate", "aggr", "disk", "raid"]):
            op_type = "aggregate_operation"
            requires_write = True
        elif any(k in intent for k in ["snapshot", "snap", "backup"]):
            op_type = "snapshot_operation"
            requires_write = "delete" in intent or "restore" in intent
        elif any(k in intent for k in ["lun", "igroup", "san", "iscsi", "fc"]):
            op_type = "san_operation"
            requires_write = "create" in intent or "delete" in intent or "map" in intent
        else:
            op_type = "assessment"
            requires_write = False

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "platform": "NetApp ONTAP",
            "assessment": f"NetApp {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify ONTAP cluster health and node status",
                "Check aggregate space before volume operations",
                "Confirm SnapMirror relationship state before DR operations",
                "Verify LUN alignment for SAN workloads",
                "Review ONTAP EMS log for recent errors",
            ],
            "risks": [
                "Aggregate full condition during volume growth",
                "SnapMirror lag exceeding RPO during maintenance",
                "LUN offline impact on connected hosts",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="NetApp ONTAP Documentation and TR library (netapp.com/us/documentation)",
                claim="NetApp ONTAP operations are fully documented through official TR documents.",
                confidence_contribution=0.90,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="NetApp Proven Architecture guidelines",
                claim="NetApp Proven Architectures define pre-operation health check requirements.",
                confidence_contribution=0.82,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="NetApp SAN Administration best practices",
                claim="LUN alignment and host connectivity verification before SAN changes is standard practice.",
                confidence_contribution=0.70,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        tier = (
            ApprovalTier.TIER_2
            if op == "aggregate_operation"
            else (ApprovalTier.TIER_1 if requires_write else ApprovalTier.TIER_0)
        )
        blast = (
            BlastRadius.DOMAIN
            if op in ("aggregate_operation", "replication_operation")
            else (BlastRadius.LOCAL if requires_write else BlastRadius.NONE)
        )
        rollback = (
            [
                "1. Create SnapVault/snapshot backup of affected volumes",
                "2. Record current aggregate and volume states",
                "3. Document SnapMirror relationship status",
                "4. Rollback: restore from snapshot or re-establish SnapMirror",
                "5. Verify data accessibility post-rollback",
            ]
            if requires_write
            else []
        )

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[NetApp] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"NetApp ONTAP operational assessment. Op: {op}. Write: {requires_write}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not proceed if aggregate utilisation > 95%",
                "Do not break SnapMirror during active DR window",
                "Do not resize LUNs while hosts have active I/O unless host-aware resize is confirmed",
            ],
        )
