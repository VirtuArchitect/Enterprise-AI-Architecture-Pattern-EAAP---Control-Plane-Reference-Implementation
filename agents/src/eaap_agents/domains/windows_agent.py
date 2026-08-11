"""Windows Domain Agent - Active Directory, IIS, Hyper-V, Windows Server."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest

from ..base_agent import DomainAgent


class WindowsAgent(DomainAgent):
    @property
    def domain(self) -> DomainType:
        return DomainType.WINDOWS

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(
            k in intent
            for k in ["active directory", "ad", "domain controller", "dc", "gpo", "group policy"]
        ):
            op_type = "active_directory_operation"
            requires_write = any(
                k in intent
                for k in ["add", "remove", "modify", "create", "delete", "promote", "demote"]
            )
            blast = BlastRadius.CROSS_DOMAIN  # AD changes affect all Windows systems
        elif any(k in intent for k in ["hyper-v", "hyperv", "virtual machine", "vm", "replica"]):
            op_type = "hyperv_operation"
            requires_write = any(k in intent for k in ["create", "delete", "migrate", "checkpoint"])
            blast = BlastRadius.DOMAIN if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["iis", "web server", "site", "app pool"]):
            op_type = "iis_operation"
            requires_write = any(
                k in intent for k in ["deploy", "modify", "stop", "start", "recycle"]
            )
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["patch", "update", "windows update", "wsus", "cumulative"]):
            op_type = "patching_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
        else:
            op_type = "assessment"
            requires_write = False
            blast = BlastRadius.NONE

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "platform": "Windows Server / Active Directory",
            "assessment": f"Windows {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify AD replication health across all domain controllers",
                "Check Windows Event Log for critical errors before proceeding",
                "Confirm FSMO role holder availability",
                "Verify DNS resolution for domain-joined systems",
                "Check Windows Update compliance state across scope",
            ],
            "risks": [
                "AD replication conflicts on schema/GPO changes",
                "Authentication disruption during DC maintenance",
                "Application compatibility issues after patching",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Microsoft Learn documentation (learn.microsoft.com)",
                claim="Windows Server and Active Directory operations are fully documented by Microsoft.",
                confidence_contribution=0.92,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="Microsoft Security Compliance Toolkit and CIS Benchmark for Windows Server",
                claim="Pre-change AD health checks are mandated in Microsoft and CIS hardening frameworks.",
                confidence_contribution=0.85,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Active Directory operations best practices (Microsoft Premier Support)",
                claim="AD replication verification is required before DC-level changes.",
                confidence_contribution=0.78,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        tier = (
            ApprovalTier.TIER_3
            if op == "active_directory_operation" and blast == BlastRadius.CROSS_DOMAIN
            else ApprovalTier.TIER_2
            if op == "patching_operation"
            else ApprovalTier.TIER_1
            if requires_write
            else ApprovalTier.TIER_0
        )
        rollback = (
            [
                "1. Create AD system state backup (NTBackup/Windows Server Backup)",
                "2. Export GPO configuration backup",
                "3. Document current FSMO role holders",
                "4. Rollback: restore AD system state backup",
                "5. Verify AD replication convergence post-rollback",
                "6. Test authentication and group policy application",
            ]
            if requires_write
            else []
        )

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Windows] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Windows operational assessment. Op: {op}. Write: {requires_write}. Blast: {blast.value}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not demote the sole remaining writable DC",
                "Do not modify schema during business hours",
                "Do not apply patches to all DCs simultaneously - use staged rollout",
            ],
        )
