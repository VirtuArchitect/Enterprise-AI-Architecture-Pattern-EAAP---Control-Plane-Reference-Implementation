"""
EAAP Plugin SDK - Example Custom Domain Agent

This example shows how to build a custom domain agent using the Plugin SDK.
Drop this file as plugin.py in a plugin directory and the PluginLoader will discover it.
"""

from __future__ import annotations

# Import the base agent from eaap_agents
import sys
from typing import Any, Dict, List

from eaap_sdk.agent_plugin import AgentPlugin, PluginManifest
from eaap_shared.enums import ApprovalTier, BlastRadius, DomainType, EvidenceClass
from eaap_shared.models import (
    DomainRecommendation,
    EvidenceItem,
    OrchestrationRequest,
)

sys.path.insert(0, '../agents/src')
from eaap_agents.base_agent import DomainAgent


class ExampleCustomAgent(DomainAgent, AgentPlugin):
    """Example custom domain agent built with the EAAP Plugin SDK."""

    @property
    def manifest(self) -> PluginManifest:
        return PluginManifest(
            plugin_id="com.example.custom-storage-agent",
            name="Example Custom Storage Agent",
            version="1.0.0",
            author="Example Corp <ops@example.com>",
            description="Custom storage platform agent for Example Corp infrastructure",
            domain=DomainType.NETAPP,  # Override an existing domain or register new
            capabilities=["storage-assessment", "capacity-planning"],
            requires_write=False,
            evidence_sources=["Example Corp Storage Runbook v2.3", "NetApp TR-4987"],
        )

    @property
    def domain(self) -> DomainType:
        return DomainType.NETAPP

    @property
    def agent_version(self) -> str:
        return "1.0.0"

    async def _assess(self, request: OrchestrationRequest) -> Dict[str, Any]:
        return {
            "op_type": "custom_storage_assessment",
            "requires_write": False,
            "blast": BlastRadius.NONE,
            "platform": "Example Corp Custom Storage",
            "assessment": f"Custom assessment: {request.intent[:100]}",
            "considerations": ["Verify Example Corp storage health dashboard"],
            "risks": [],
        }

    def _classify_evidence(self, assessment: Dict[str, Any]) -> List[EvidenceItem]:
        return [
            EvidenceItem(
                evidence_class=EvidenceClass.BEST_PRACTICE,
                source="Example Corp Storage Runbook v2.3",
                claim="Custom storage operational procedures per Example Corp standards.",
                confidence_contribution=0.70,
            ),
        ]

    def _build_recommendation(self, request, assessment, evidence, confidence):
        return DomainRecommendation(
            domain=self.domain,
            correlation_id=request.correlation_id,
            recommendation=f"[Custom Storage] {assessment['assessment']}",
            rationale="Custom agent assessment via EAAP Plugin SDK.",
            confidence_score=confidence,
            evidence=evidence,
            required_approval_tier=ApprovalTier.TIER_0,
            blast_radius=BlastRadius.NONE,
            preconditions=assessment["considerations"],
            rollback_steps=[],
        )
