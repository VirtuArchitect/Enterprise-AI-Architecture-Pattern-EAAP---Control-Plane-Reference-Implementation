"""RHEL Domain Agent - Red Hat Enterprise Linux, RPM, systemd, SELinux."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest

from ..base_agent import DomainAgent


class RHELAgent(DomainAgent):
    @property
    def domain(self) -> DomainType:
        return DomainType.RHEL

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["kernel", "grub", "boot", "dracut"]):
            op_type = "kernel_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
        elif any(
            k in intent for k in ["rpm", "yum", "dnf", "package", "update", "patch", "errata"]
        ):
            op_type = "package_operation"
            requires_write = True
            blast = BlastRadius.LOCAL
        elif any(k in intent for k in ["selinux", "setenforce", "policy", "fcontext"]):
            op_type = "selinux_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
        elif any(k in intent for k in ["systemd", "service", "unit", "daemon"]):
            op_type = "service_operation"
            requires_write = any(
                k in intent for k in ["enable", "disable", "stop", "start", "restart"]
            )
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["lvm", "vg", "lv", "pv", "filesystem", "xfs", "ext4"]):
            op_type = "storage_operation"
            requires_write = any(
                k in intent for k in ["create", "delete", "resize", "extend", "reduce"]
            )
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
        else:
            op_type = "assessment"
            requires_write = False
            blast = BlastRadius.NONE

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "platform": "Red Hat Enterprise Linux",
            "assessment": f"RHEL {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify system subscription status (subscription-manager status)",
                "Check /var/log/messages and journald for existing errors",
                "Verify filesystem space on /boot, /, /var",
                "Check current SELinux enforcement mode",
                "Confirm systemd unit dependencies before service changes",
            ],
            "risks": [
                "Kernel update may require reboot and post-reboot validation",
                "SELinux policy changes may block application services",
                "LVM reduce operations can cause data loss if not sized correctly",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Red Hat Customer Portal documentation (access.redhat.com)",
                claim="RHEL system administration is fully documented in the Red Hat Customer Portal.",
                confidence_contribution=0.92,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="CIS Red Hat Enterprise Linux Benchmark",
                claim="Pre-operation system health checks are defined in CIS RHEL hardening standards.",
                confidence_contribution=0.84,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Red Hat Performance and Tuning Guide",
                claim="Filesystem space checks before package operations prevent failed transactions.",
                confidence_contribution=0.76,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        tier = (
            ApprovalTier.TIER_2
            if op in ("kernel_operation", "selinux_operation")
            else ApprovalTier.TIER_1
            if requires_write
            else ApprovalTier.TIER_0
        )
        rollback = (
            [
                "1. Create filesystem snapshot (LVM snapshot or VM snapshot)",
                "2. Record current kernel version: uname -r",
                "3. Record current package state: rpm -qa > /tmp/packages-before.txt",
                "4. Rollback: boot previous kernel entry from GRUB menu",
                "5. For packages: yum history undo <transaction-id>",
                "6. Verify system services post-rollback: systemctl list-units --failed",
            ]
            if requires_write
            else []
        )

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[RHEL] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"RHEL operational assessment. Op: {op}. Write: {requires_write}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not set SELinux to Permissive in production without security team approval",
                "Do not reduce LVM logical volumes containing live filesystems without backup",
                "Do not update kernel on primary node of HA cluster without failover plan",
            ],
        )
