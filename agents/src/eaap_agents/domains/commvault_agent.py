"""Commvault Domain Agent - Backup, recovery, deduplication, and data protection."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest

from ..base_agent import DomainAgent


class CommvaultAgent(DomainAgent):

    @property
    def domain(self) -> DomainType:
        return DomainType.COMMVAULT

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["restore", "recovery", "recover"]):
            op_type = "restore_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
        elif any(k in intent for k in ["backup", "schedule", "policy", "subclient"]):
            op_type = "backup_policy_operation"
            requires_write = "modify" in intent or "delete" in intent or "create" in intent
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["dedup", "deduplication", "ddb", "sidb"]):
            op_type = "dedup_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
        elif any(k in intent for k in ["media agent", "ma", "library", "tape"]):
            op_type = "media_operation"
            requires_write = "add" in intent or "remove" in intent
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
        else:
            op_type = "assessment"
            requires_write = False
            blast = BlastRadius.NONE

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "platform": "Commvault Complete Data Protection",
            "assessment": f"Commvault {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify CommServe database backup is current",
                "Check active job queue before making policy changes",
                "Confirm sufficient storage pool capacity for restore operations",
                "Verify Media Agent connectivity and disk library health",
                "Review SLA dashboard for backup job failure rate",
            ],
            "risks": [
                "Active backup jobs may be disrupted during policy changes",
                "Dedup database corruption risk during DDB rebuilds",
                "Restore window may exceed RTO if media is offline",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Commvault Documentation Portal (documentation.commvault.com)",
                claim="Commvault operational procedures are vendor-documented in full.",
                confidence_contribution=0.88,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="Commvault Best Practices Guide",
                claim="CommServe database backup verification before changes is a defined best practice.",
                confidence_contribution=0.80,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Enterprise data protection operational standards",
                claim="Active job drain before policy changes prevents backup data corruption.",
                confidence_contribution=0.72,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        tier = ApprovalTier.TIER_2 if op == "restore_operation" else (
            ApprovalTier.TIER_1 if requires_write else ApprovalTier.TIER_0
        )
        rollback = [
            "1. Export CommServe configuration before changes",
            "2. Backup CommServe database",
            "3. Document current subclient/policy configuration",
            "4. Rollback: restore CommServe configuration export",
            "5. Verify backup job completion post-rollback",
        ] if requires_write else []

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Commvault] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Commvault data protection assessment. Op: {op}. Write: {requires_write}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not modify backup policies during active backup window",
                "Do not rebuild DDB while backups are running to that DDB",
                "Do not remove media agents with active mount paths",
            ],
        )
