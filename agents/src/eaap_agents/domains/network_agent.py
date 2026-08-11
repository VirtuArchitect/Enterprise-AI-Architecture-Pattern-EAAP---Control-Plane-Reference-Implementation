"""Network Domain Agent - Routing, VLANs, firewalls, switching, BGP/OSPF."""

from __future__ import annotations

from typing import Any, Dict, List

from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import DomainRecommendation, EvidenceItem, OrchestrationRequest

from ..base_agent import DomainAgent


class NetworkAgent(DomainAgent):
    @property
    def domain(self) -> DomainType:
        return DomainType.NETWORK

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        intent = request.intent.lower()
        if any(k in intent for k in ["bgp", "ospf", "routing", "route", "prefix"]):
            op_type = "routing_operation"
            requires_write = any(
                k in intent for k in ["add", "remove", "modify", "redistribute", "summarise"]
            )
            blast = BlastRadius.CROSS_DOMAIN if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["vlan", "trunk", "access port", "802.1q"]):
            op_type = "vlan_operation"
            requires_write = any(
                k in intent for k in ["add", "remove", "create", "delete", "modify"]
            )
            blast = BlastRadius.DOMAIN if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["firewall", "acl", "access-list", "nsg", "rule", "policy"]):
            op_type = "firewall_operation"
            requires_write = any(k in intent for k in ["add", "remove", "modify", "permit", "deny"])
            blast = BlastRadius.DOMAIN if requires_write else BlastRadius.NONE
        elif any(k in intent for k in ["lag", "lacp", "bonding", "port-channel", "aggregation"]):
            op_type = "lag_operation"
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
            "platform": "Enterprise Network Infrastructure",
            "assessment": f"Network {op_type} assessment for: {request.intent[:200]}",
            "considerations": [
                "Verify current network topology and redundancy state",
                "Confirm out-of-band management access before in-band changes",
                "Review BGP/OSPF neighbour state before routing changes",
                "Verify VLAN membership consistency across switches",
                "Check interface error counters before trunk modifications",
            ],
            "risks": [
                "Routing changes may cause traffic black-holing if misconfigured",
                "VLAN removal may discard live traffic silently",
                "Firewall rule changes may inadvertently block management traffic",
            ],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.FRAMEWORK_SUPPORTED,
                source="RFC standards (IETF) for BGP, OSPF, 802.1Q",
                claim="Network protocol behaviour is defined by IETF RFCs (authoritative standards).",
                confidence_contribution=0.88,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.VENDOR_SUPPORTED,
                source="Cisco/Juniper/Arista vendor documentation",
                claim="Platform-specific implementation details are vendor-documented.",
                confidence_contribution=0.84,
            ),
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="NIST SP 800-41 Guidelines on Firewalls and Firewall Policy",
                claim="Out-of-band management access confirmation before in-band changes is a security requirement.",
                confidence_contribution=0.80,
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
            if blast == BlastRadius.DOMAIN
            else ApprovalTier.TIER_1
            if requires_write
            else ApprovalTier.TIER_0
        )
        rollback = (
            [
                "1. Export current running configuration (copy run start / show run > backup.cfg)",
                "2. Capture routing table state: show ip route / show bgp summary",
                "3. Document VLAN database state",
                "4. Rollback: load configuration backup via out-of-band console",
                "5. Verify routing convergence and connectivity post-rollback",
                "6. Confirm OOB management is not impacted",
            ]
            if requires_write
            else []
        )

        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=(
                f"[Network] {assessment['assessment']}\n\nConsiderations:\n"
                + "\n".join(f"  - {c}" for c in assessment["considerations"])
            ),
            rationale=f"Network operational assessment. Op: {op}. Write: {requires_write}. Blast: {blast.value}.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=tier,
            blast_radius=blast,
            preconditions=assessment["considerations"],
            rollback_steps=rollback,
            contraindications=[
                "Do not modify routing without confirmed out-of-band management access",
                "Do not remove VLANs carrying management traffic",
                "Do not apply ACLs that block ICMP without explicit approval from operations",
            ],
        )
