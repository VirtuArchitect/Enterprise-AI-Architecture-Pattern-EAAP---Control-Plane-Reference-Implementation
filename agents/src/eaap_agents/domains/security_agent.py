"""Security Domain Agent - Vulnerability management, patching, hardening, CVE assessment."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest

from ..base_agent import DomainAgent


class SecurityAgent(DomainAgent):
    @property
    def domain(self) -> DomainType:
        return DomainType.SECURITY

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["cve", "vulnerability", "exploit", "cvss"]):
            op_type = "vulnerability_assessment"
            requires_write = any(k in intent for k in ["patch", "remediate", "fix", "mitigate"])
            blast = BlastRadius.CROSS_DOMAIN if requires_write else BlastRadius.NONE
            severity = (
                "critical"
                if any(k in intent for k in ["critical", "cvss 9", "cvss 10", "rce", "zero-day"])
                else "medium"
            )
        elif any(
            k in intent for k in ["harden", "hardening", "cis", "stig", "benchmark", "compliance"]
        ):
            op_type = "hardening_operation"
            requires_write = True
            blast = BlastRadius.DOMAIN
            severity = "medium"
        elif any(k in intent for k in ["certificate", "tls", "ssl", "pki", "cert"]):
            op_type = "certificate_operation"
            requires_write = any(k in intent for k in ["renew", "replace", "revoke", "install"])
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
            severity = "high" if "expire" in intent or "expired" in intent else "low"
        elif any(k in intent for k in ["siem", "log", "audit", "detection", "alert"]):
            op_type = "detection_operation"
            requires_write = any(k in intent for k in ["configure", "enable", "disable", "modify"])
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
            severity = "medium"
        else:
            op_type = "security_assessment"
            requires_write = False
            blast = BlastRadius.NONE
            severity = "low"

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "severity": severity,
            "platform": "Enterprise Security",
            "assessment": f"Security {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Cross-reference CVE against vendor security advisories",
                "Assess CVSS score and exploitability metrics",
                "Verify patch availability and test environment validation",
                "Check for compensating controls that reduce exploitability",
                "Confirm vulnerability scanner coverage of affected scope",
            ],
            "risks": [
                "Unpatched critical CVEs may be actively exploited",
                "CIS hardening changes may break application compatibility",
                "Certificate renewal during peak hours may cause service disruption",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        items = [
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="NIST National Vulnerability Database (NVD) / CVE Program",
                claim="CVE vulnerability data is maintained by NIST NVD as an authoritative framework source.",
                confidence_contribution=0.90,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Vendor security advisories (Red Hat, Microsoft, VMware, etc.)",
                claim="Vendor security advisories provide patch availability and severity ratings.",
                confidence_contribution=0.88,
            ),
        ]
        if assessment["op_type"] == "hardening_operation":
            items.append(
                EvidenceItem(
                    evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                    source="CIS Benchmarks / DISA STIGs",
                    claim="CIS Benchmarks and STIGs define hardening baselines for enterprise systems.",
                    confidence_contribution=0.86,
                )
            )
        else:
            items.append(
                EvidenceItem(
                    evidence_class=EvidenceClass.BEST_PRACTICE,
                    source="Enterprise vulnerability management best practices",
                    claim="Compensating control assessment before patch application is a security best practice.",
                    confidence_contribution=0.72,
                )
            )
        return items

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        severity = assessment["severity"]
        tier = (
            ApprovalTier.TIER_3
            if blast == BlastRadius.CROSS_DOMAIN
            else ApprovalTier.TIER_2
            if severity == "critical" and requires_write
            else ApprovalTier.TIER_1
            if requires_write
            else ApprovalTier.TIER_0
        )
        rollback = (
            [
                "1. Create system snapshot before remediation",
                "2. Document current security configuration state",
                "3. Test patch in isolated environment before production application",
                "4. Rollback: revert system snapshot",
                "5. Verify compensating controls are re-enabled post-rollback",
                "6. Notify SOC of rollback event",
            ]
            if requires_write
            else []
        )

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Security] {assessment['assessment']}\n"
                f"Severity: {severity.upper()}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Security assessment. Op: {op}. Severity: {severity}. Write: {requires_write}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not apply unvalidated patches to production without test environment confirmation",
                "Do not disable security monitoring without SOC notification and compensating control",
                "Do not revoke certificates without replacement ready",
            ],
        )
