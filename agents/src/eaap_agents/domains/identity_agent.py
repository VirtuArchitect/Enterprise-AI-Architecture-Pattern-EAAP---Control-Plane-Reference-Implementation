"""Identity Domain Agent - IAM, SSO, LDAP, OAuth, Keycloak, OIDC."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest

from ..base_agent import DomainAgent


class IdentityAgent(DomainAgent):
    @property
    def domain(self) -> DomainType:
        return DomainType.IDENTITY

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(
            k in intent
            for k in ["user", "account", "password", "credential", "mfa", "multi-factor"]
        ):
            op_type = "user_account_operation"
            requires_write = any(
                k in intent for k in ["create", "delete", "disable", "reset", "enable"]
            )
            blast = BlastRadius.LOCAL if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["group", "role", "rbac", "permission", "entitlement"]):
            op_type = "rbac_operation"
            requires_write = any(
                k in intent for k in ["add", "remove", "modify", "assign", "revoke"]
            )
            blast = BlastRadius.DOMAIN if requires_write else BlastRadius.NONE
        elif any(
            k in intent for k in ["sso", "saml", "oidc", "oauth", "federation", "keycloak", "idp"]
        ):
            op_type = "federation_operation"
            requires_write = any(
                k in intent for k in ["configure", "modify", "disable", "rotate", "add"]
            )
            blast = BlastRadius.CROSS_DOMAIN if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["ldap", "directory", "schema", "attribute"]):
            op_type = "directory_operation"
            requires_write = any(k in intent for k in ["modify", "extend", "add", "delete"])
            blast = BlastRadius.CROSS_DOMAIN if requires_write else BlastRadius.NONE
        else:
            op_type = "assessment"
            requires_write = False
            blast = BlastRadius.NONE

        return {
            "op_type": op_type,
            "requires_write": requires_write,
            "blast": blast,
            "platform": "Enterprise Identity & Access Management",
            "assessment": f"Identity {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify IdP/Keycloak/AD service health before changes",
                "Confirm break-glass emergency account availability",
                "Review current session count to assess disruption impact",
                "Verify LDAP replication health for directory changes",
                "Check SAML/OIDC certificate validity",
            ],
            "risks": [
                "SSO configuration changes may lock out all federated users",
                "Role changes may immediately revoke access to production systems",
                "Directory schema extensions are difficult to reverse",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="OAuth 2.0 RFC 6749, OIDC Core 1.0, SAML 2.0 specification",
                claim="Identity federation protocols are defined by authoritative IETF/OASIS standards.",
                confidence_contribution=0.90,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Keycloak documentation / Microsoft Entra ID documentation",
                claim="IdP operational procedures are vendor-documented.",
                confidence_contribution=0.85,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="NIST SP 800-63 Digital Identity Guidelines",
                claim="Break-glass account verification before IAM changes is required by NIST 800-63.",
                confidence_contribution=0.82,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        requires_write = assessment["requires_write"]
        op = assessment["op_type"]
        blast = assessment["blast"]
        tier = (
            ApprovalTier.TIER_3
            if blast == BlastRadius.CROSS_DOMAIN
            else ApprovalTier.TIER_2
            if op == "federation_operation"
            else ApprovalTier.TIER_1
            if requires_write
            else ApprovalTier.TIER_0
        )
        rollback = (
            [
                "1. Export current IdP/LDAP configuration",
                "2. Verify break-glass account is functional",
                "3. Document current role assignments and group memberships",
                "4. Rollback: restore IdP configuration export",
                "5. Verify federation trust restoration",
                "6. Test break-glass account access post-rollback",
            ]
            if requires_write
            else []
        )

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Identity] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Identity operational assessment. Op: {op}. Write: {requires_write}. Blast: {blast.value}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not modify SSO configuration without break-glass account confirmed functional",
                "Do not delete groups with active production role bindings",
                "Do not extend LDAP schema in production without test directory validation",
            ],
        )
