"""EAAP Orchestration Pipeline - Implements EAAP-ARCH-003 decision flow.

Decision flow per EAAP-ARCH-003:
  Input → Intent Classification → Domain Delegation → Evidence Aggregation →
  Conflict Detection → Conflict Arbitration → Confidence Assessment →
  Governance Evaluation → Escalation/Approval Routing → Output

This pipeline is the authoritative implementation of the EAAP orchestration logic.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from eaap_shared.confidence import (
    aggregate_domain_confidences,
    compute_evidence_confidence,
    derive_lowest_evidence_class,
)
from eaap_shared.enums import (
    ApprovalTier,
    BlastRadius,
    ConflictResolution,
    DomainType,
    EvidenceClass,
    ExecutionState,
    GovernanceVerdict,
    OrchestrationDecision,
)
from eaap_shared.logging import get_logger
from eaap_shared.models import (
    ApprovalRequest,
    ConflictRecord,
    DomainRecommendation,
    EvidenceBundle,
    EvidenceItem,
    ExecutionToken,
    GovernanceDecision,
    OrchestrationRequest,
    OrchestrationResponse,
    PolicyViolation,
    RollbackPlan,
)

from ..domain_registry import DomainAgentRegistry, build_domain_registry_from_environment
from ..integration_clients import (
    EvidenceClient,
    PolicyClient,
    build_evidence_client_from_environment,
    build_policy_client_from_environment,
)

logger = get_logger(__name__)

# Confidence thresholds (mirrored from eaap_shared.confidence for pipeline logic)
PROCEED_AUTOMATED_THRESHOLD = 0.85
ESCALATION_MINIMUM = 0.40


class OrchestrationPipeline:
    """Deterministic orchestration pipeline per EAAP-ARCH-003.

    The pipeline enforces the EAAP decision flow and delegates to:
    - Domain agent registry (for real agent calls)
    - Governance engine (for rule evaluation)
    - Conflict resolver
    - Approval router

    In Phase 1, domain agent calls are stubbed - the pipeline structure
    is complete and production-ready. Real agent integration occurs in Phase 2.
    """

    def __init__(
        self,
        domain_registry: Optional[DomainAgentRegistry] = None,
        governance_client: Optional[Any] = None,
        approval_client: Optional[Any] = None,
        evidence_client: Optional[EvidenceClient] = None,
        policy_client: Optional[PolicyClient] = None,
    ) -> None:
        self._domain_registry = domain_registry
        self._governance_client = governance_client
        self._approval_client = approval_client
        self._evidence_client = evidence_client
        self._policy_client = policy_client

    @classmethod
    def from_environment(cls) -> "OrchestrationPipeline":
        """Create a pipeline wired to real domain agents when configured."""

        return cls(
            domain_registry=build_domain_registry_from_environment(),
            evidence_client=build_evidence_client_from_environment(),
            policy_client=build_policy_client_from_environment(),
        )

    async def execute(
        self,
        request: OrchestrationRequest,
    ) -> OrchestrationResponse:
        """Execute the full EAAP orchestration pipeline."""

        logger.info(
            "Pipeline started",
            request_id=request.request_id,
            correlation_id=request.correlation_id,
            intent_length=len(request.intent),
        )

        # Step 1: Intent classification and domain mapping
        target_domains = self._classify_intent(request)
        logger.info("Intent classified", domains=[d.value for d in target_domains])

        # Step 2: Domain delegation - collect recommendations from each domain
        recommendations = await self._delegate_to_domains(request, target_domains)
        recommendations = await self._enrich_recommendations_with_evidence(
            request, recommendations
        )
        logger.info("Domain delegation complete", num_recommendations=len(recommendations))

        # Step 3: Conflict detection
        conflicts = self._detect_conflicts(recommendations)
        if conflicts:
            logger.warning("Conflicts detected", num_conflicts=len(conflicts))
            conflicts = self._resolve_conflicts(conflicts, recommendations)

        # Step 4: Confidence aggregation
        aggregate_confidence = aggregate_domain_confidences(recommendations)
        logger.info("Confidence aggregated", confidence=aggregate_confidence)

        # Step 5: Build rollback plan before governance so GR-009 can evaluate it.
        rollback_plan = self._build_rollback_plan(request, recommendations)

        # Step 6: Governance evaluation
        governance_decision = await self._evaluate_governance(
            request, recommendations, conflicts, rollback_plan
        )
        policy_violations = await self._evaluate_policy(request, recommendations)
        if any(violation.blocking for violation in policy_violations):
            governance_decision = governance_decision.model_copy(
                update={
                    "verdict": GovernanceVerdict.BLOCK,
                    "rationale": governance_decision.rationale
                    + " Blocking organisational policy violation(s): "
                    + "; ".join(
                        violation.violation_description
                        for violation in policy_violations
                        if violation.blocking
                    ),
                }
            )
        logger.info(
            "Governance decision",
            verdict=governance_decision.verdict,
            confidence=governance_decision.aggregate_confidence,
            policy_violations=len(policy_violations),
        )

        # Step 7: Map to orchestration decision + produce output
        orchestration_decision = self._map_decision(governance_decision)
        recommendation_text, rationale = self._synthesise_recommendation(
            recommendations, conflicts, governance_decision
        )

        # Step 8: Build approval request if needed
        approval_request: Optional[ApprovalRequest] = None
        if (
            governance_decision.verdict != GovernanceVerdict.BLOCK
            and governance_decision.required_approval_tier != ApprovalTier.TIER_0
        ):
            approval_request = self._build_approval_request(
                request, governance_decision, recommendations
            )

        # Step 9: Build execution token if PROCEED and T0
        execution_token: Optional[ExecutionToken] = None
        if (
            governance_decision.verdict == GovernanceVerdict.PROCEED
            and governance_decision.required_approval_tier == ApprovalTier.TIER_0
        ):
            execution_token = self._issue_execution_token(request, recommendations, rollback_plan)

        response = OrchestrationResponse(
            correlation_id=request.correlation_id,
            request_id=request.request_id,
            decision=orchestration_decision,
            governance=governance_decision,
            recommendation=recommendation_text,
            rationale=rationale,
            domain_recommendations=recommendations,
            conflicts_detected=conflicts,
            conflicts_resolved=all(c.resolved_at is not None for c in conflicts),
            aggregate_confidence=aggregate_confidence,
            required_approval_tier=governance_decision.required_approval_tier,
            execution_token=execution_token,
            approval_request=approval_request,
            policy_violations=policy_violations,
            summary_for_approver=self._build_approver_summary(
                approval_request, governance_decision, recommendations
            ) if approval_request else None,
            cab_integration_payload=self._build_cab_payload(request, governance_decision)
            if request.change_request_id else None,
        )

        logger.info(
            "Pipeline complete",
            decision=orchestration_decision.value,
            confidence=aggregate_confidence,
        )
        return response

    # ── Intent Classification ────────────────────────────────────────────

    def _classify_intent(self, request: OrchestrationRequest) -> List[DomainType]:
        """Map intent to required domain agents.

        If the request specifies domains explicitly, honour that list.
        Otherwise, apply keyword-based classification (Phase 1 stub - Phase 2
        replaces this with an LLM-based intent classifier).
        """
        if request.requested_domains:
            return request.requested_domains

        intent_lower = request.intent.lower()
        domains: List[DomainType] = []

        domain_keywords: Dict[DomainType, List[str]] = {
            DomainType.NUTANIX: ["nutanix", "prism", "ahv", "acropolis"],
            DomainType.VMWARE: ["vmware", "vsphere", "vcenter", "esxi", "vsan"],
            DomainType.NETAPP: ["netapp", "ontap", "san", "nas", "storage"],
            DomainType.COMMVAULT: ["commvault", "backup", "recovery", "restore"],
            DomainType.WINDOWS: ["windows", "active directory", "ad", "iis", "hyper-v"],
            DomainType.RHEL: ["rhel", "linux", "rpm", "yum", "dnf", "red hat"],
            DomainType.NETWORK: ["network", "routing", "vlan", "firewall", "switch"],
            DomainType.SECURITY: ["security", "vulnerability", "patch", "cve", "hardening"],
            DomainType.IDENTITY: ["identity", "iam", "sso", "ldap", "keycloak", "oauth"],
            DomainType.DATABASE: ["database", "postgres", "mysql", "oracle", "sql"],
            DomainType.KUBERNETES: ["kubernetes", "k8s", "helm", "pod", "deployment", "container"],
            DomainType.AUTOMATION: ["automation", "ansible", "terraform", "pipeline", "ci/cd"],
        }

        for domain, keywords in domain_keywords.items():
            if any(kw in intent_lower for kw in keywords):
                domains.append(domain)

        if not domains:
            # Default to orchestrator meta-domain when no specific domain matches
            logger.warning("No domain keywords matched; defaulting to general assessment")

        return domains or [DomainType.ORCHESTRATOR]

    async def _enrich_recommendations_with_evidence(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> List[DomainRecommendation]:
        if not self._evidence_client:
            return recommendations

        enriched: List[DomainRecommendation] = []
        for rec in recommendations:
            try:
                retrieved = await self._evidence_client.retrieve(
                    query=request.intent,
                    domain=rec.domain,
                    top_k=5,
                )
            except Exception as exc:
                logger.warning(
                    "Evidence retrieval failed; using agent evidence only",
                    domain=rec.domain.value,
                    error=str(exc),
                )
                enriched.append(rec)
                continue

            if not retrieved or not retrieved.items:
                enriched.append(rec)
                continue

            merged_items = rec.evidence.items + retrieved.items
            merged_bundle = rec.evidence.model_copy(
                update={
                    "items": merged_items,
                    "lowest_class": derive_lowest_evidence_class(merged_items),
                }
            )
            merged_bundle = merged_bundle.model_copy(
                update={"aggregate_confidence": compute_evidence_confidence(merged_bundle)}
            )
            enriched.append(
                rec.model_copy(
                    update={
                        "evidence": merged_bundle,
                        "confidence_score": min(
                            1.0,
                            max(rec.confidence_score, merged_bundle.aggregate_confidence),
                        ),
                        "metadata": {
                            **rec.metadata,
                            "evidence_engine": {
                                "items_added": len(retrieved.items),
                                "aggregate_confidence": retrieved.aggregate_confidence,
                            },
                        },
                    }
                )
            )
        return enriched

    # ── Domain Delegation ────────────────────────────────────────────────

    async def _delegate_to_domains(
        self,
        request: OrchestrationRequest,
        domains: List[DomainType],
    ) -> List[DomainRecommendation]:
        """Delegate to domain agents and collect structured recommendations.

        Phase 1: Returns deterministic stub recommendations.
        Phase 2: This will call the domain agent registry.
        """
        if self._domain_registry:
            return await self._domain_registry.delegate(request, domains)

        # Phase 1 stub: produce a representative recommendation per domain
        return [self._stub_recommendation(request, domain) for domain in domains]

    def _stub_recommendation(
        self, request: OrchestrationRequest, domain: DomainType
    ) -> DomainRecommendation:
        """Stub domain recommendation for Phase 1 pipeline validation."""
        evidence_item = EvidenceItem(
            evidence_class=EvidenceClass.BEST_PRACTICE,
            source="EAAP-ARCH-001 v1.0",
            claim=f"Domain agent '{domain.value}' has assessed the request.",
            confidence_contribution=0.75,
        )
        bundle = EvidenceBundle(
            domain=domain,
            items=[evidence_item],
            aggregate_confidence=0.75,
            lowest_class=EvidenceClass.BEST_PRACTICE,
        )
        return DomainRecommendation(
            domain=domain,
            correlation_id=request.correlation_id,
            recommendation=f"[STUB] Domain '{domain.value}' assessment of: {request.intent[:100]}",
            rationale=f"Phase 1 stub recommendation from domain agent '{domain.value}'.",
            confidence_score=0.75,
            evidence=bundle,
            required_approval_tier=ApprovalTier.TIER_1,
            blast_radius=BlastRadius.LOCAL,
            preconditions=["Stub: verify preconditions in Phase 2 implementation"],
            rollback_steps=["Stub: define rollback steps in Phase 2 implementation"],
        )

    # ── Conflict Detection ───────────────────────────────────────────────

    def _detect_conflicts(
        self, recommendations: List[DomainRecommendation]
    ) -> List[ConflictRecord]:
        """Detect conflicts between domain recommendations.

        Phase 1: Detects approval tier and blast radius conflicts.
        Phase 2: Adds semantic conflict detection via LLM comparison.
        """
        conflicts: List[ConflictRecord] = []

        # Check for blast radius disagreements
        blast_radii = {r.domain: r.blast_radius for r in recommendations}
        tier_order = [
            BlastRadius.NONE, BlastRadius.MINIMAL, BlastRadius.LOCAL,
            BlastRadius.DOMAIN, BlastRadius.CROSS_DOMAIN, BlastRadius.PLATFORM,
        ]
        radii_values = list(blast_radii.values())
        if radii_values:
            max_idx = max(tier_order.index(r) for r in radii_values)
            min_idx = min(tier_order.index(r) for r in radii_values)
            if max_idx - min_idx >= 2:  # Significant divergence
                conflicting = [
                    d for d, r in blast_radii.items()
                    if tier_order.index(r) in (min_idx, max_idx)
                ]
                conflicts.append(
                    ConflictRecord(
                        correlation_id=recommendations[0].correlation_id,
                        conflicting_domains=conflicting,
                        conflict_description=(
                            f"Significant blast radius disagreement: domains assess "
                            f"impact from {tier_order[min_idx].value} to {tier_order[max_idx].value}."
                        ),
                        conflict_severity=0.6,
                        resolution_strategy=ConflictResolution.MOST_CONSERVATIVE,
                    )
                )

        return conflicts

    def _resolve_conflicts(
        self,
        conflicts: List[ConflictRecord],
        recommendations: List[DomainRecommendation],
    ) -> List[ConflictRecord]:
        """Apply MOST_CONSERVATIVE resolution per GR-006."""
        now = datetime.now(timezone.utc)
        resolved = []
        for conflict in conflicts:
            if conflict.resolution_strategy == ConflictResolution.MOST_CONSERVATIVE:
                resolved.append(
                    conflict.model_copy(update={
                        "resolved_at": now,
                        "resolved_by": "governance-engine/gr006-conservative",
                        "resolution_notes": (
                            "GR-006: Most conservative recommendation applied. "
                            "Highest blast radius and lowest confidence governs."
                        ),
                    })
                )
            else:
                resolved.append(conflict)
        return resolved

    # ── Governance ───────────────────────────────────────────────────────

    async def _evaluate_governance(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
        conflicts: List[ConflictRecord],
        rollback_plan: Optional[RollbackPlan] = None,
    ) -> GovernanceDecision:
        """Call governance engine (inline in Phase 1; HTTP client in Phase 2)."""
        if self._governance_client:
            try:
                return await self._governance_client.evaluate(
                    request,
                    recommendations,
                    conflicts,
                    rollback_plan=rollback_plan,
                )
            except TypeError as exc:
                if "rollback_plan" not in str(exc):
                    raise
                return await self._governance_client.evaluate(
                    request,
                    recommendations,
                    conflicts,
                )

        # Phase 1: inline governance evaluation
        from eaap_governance.engine import GovernanceEngine  # type: ignore[import]
        engine = GovernanceEngine()
        return engine.evaluate(request, recommendations, conflicts, rollback_plan=rollback_plan)

    async def _evaluate_policy(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> List[PolicyViolation]:
        if self._policy_client:
            try:
                return await self._policy_client.evaluate(request, recommendations)
            except Exception as exc:
                logger.warning(
                    "Policy service evaluation failed; falling back to inline policy engine",
                    error=str(exc),
                )

        try:
            from eaap_policy.policies import PolicyEngine  # type: ignore[import]
        except Exception:
            return []
        return PolicyEngine().evaluate(request, recommendations)

    def _build_rollback_plan(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
    ) -> Optional[RollbackPlan]:
        """Derive the rollback plan required by GR-009 for execution-phase recommendations."""
        execution_recommendations = [rec for rec in recommendations if rec.rollback_steps]
        if not execution_recommendations:
            return None

        primary = execution_recommendations[0]
        rollback_steps: List[str] = []
        target_resources: List[str] = []

        for rec in execution_recommendations:
            rollback_steps.extend(
                f"[{rec.domain.value}] {step}" for step in rec.rollback_steps
            )
            target_resources.extend(rec.preconditions)

        return RollbackPlan(
            correlation_id=request.correlation_id,
            created_by=request.submitted_by,
            target_domain=primary.domain,
            target_resources=target_resources or ["execution-targets-derived-during-approval"],
            rollback_steps=rollback_steps,
        )

    # ── Output Synthesis ─────────────────────────────────────────────────

    def _synthesise_recommendation(
        self,
        recommendations: List[DomainRecommendation],
        conflicts: List[ConflictRecord],
        governance: GovernanceDecision,
    ) -> Tuple[str, str]:
        """Produce ONE authoritative recommendation per EAAP-ARCH-003."""
        if governance.verdict == GovernanceVerdict.BLOCK:
            rec_text = (
                "REQUEST BLOCKED: Governance evaluation has produced a BLOCK verdict. "
                "No execution may proceed. "
                + governance.rationale
            )
            rationale = (
                f"Blocked by governing rule(s): "
                f"{', '.join(r.value for r in governance.blocking_rules)}. "
                + governance.rationale
            )
            return rec_text, rationale

        if not recommendations:
            return "No domain assessments available.", "No domain agents were engaged."

        # Apply GR-006: use most conservative (lowest confidence) recommendation as anchor
        anchor = min(recommendations, key=lambda r: r.confidence_score)

        domain_summaries = "\n".join(
            f"  - [{r.domain.value}] (confidence: {r.confidence_score:.2f}): {r.recommendation}"
            for r in recommendations
        )

        conflict_note = ""
        if conflicts:
            unresolved = [c for c in conflicts if c.resolved_at is None]
            resolved = [c for c in conflicts if c.resolved_at is not None]
            if unresolved:
                conflict_note = f"\n\nWARNING: {len(unresolved)} unresolved conflict(s) detected."
            elif resolved:
                conflict_note = (
                    f"\n\nNote: {len(resolved)} conflict(s) were detected and resolved "
                    "using the MOST_CONSERVATIVE strategy (GR-006)."
                )

        rec_text = (
            f"AUTHORITATIVE RECOMMENDATION (confidence: {governance.aggregate_confidence:.2f}, "
            f"tier: {governance.required_approval_tier.value})\n\n"
            f"Primary assessment (domain: {anchor.domain.value}):\n{anchor.recommendation}\n\n"
            f"Domain assessments:\n{domain_summaries}"
            + conflict_note
        )

        rationale = (
            f"Governance verdict: {governance.verdict.value}. "
            f"Aggregate confidence: {governance.aggregate_confidence:.3f}. "
            f"Required approval: {governance.required_approval_tier.value}. "
            f"{governance.rationale}"
        )

        return rec_text, rationale

    def _map_decision(self, governance: GovernanceDecision) -> OrchestrationDecision:
        """Map governance verdict to orchestration decision enum."""
        if governance.verdict == GovernanceVerdict.BLOCK:
            if governance.blocking_rules:
                return OrchestrationDecision.BLOCK_GOVERNANCE
            return OrchestrationDecision.BLOCK_POLICY

        if governance.verdict == GovernanceVerdict.ESCALATE:
            if governance.conditional_override_applicable:
                return OrchestrationDecision.ESCALATE_CONFIDENCE
            return OrchestrationDecision.PROCEED_WITH_APPROVAL

        if governance.required_approval_tier == ApprovalTier.TIER_0:
            return OrchestrationDecision.PROCEED_AUTOMATED
        return OrchestrationDecision.PROCEED_WITH_APPROVAL

    def _build_approval_request(
        self,
        request: OrchestrationRequest,
        governance: GovernanceDecision,
        recommendations: List[DomainRecommendation],
    ) -> ApprovalRequest:
        tier = governance.required_approval_tier
        tier_approver_counts = {
            ApprovalTier.TIER_1: 1,
            ApprovalTier.TIER_2: 2,
            ApprovalTier.TIER_3: 3,
        }
        required = tier_approver_counts.get(tier, 1)
        expiry_hours = {
            ApprovalTier.TIER_1: 24,
            ApprovalTier.TIER_2: 48,
            ApprovalTier.TIER_3: 72,
        }
        hours = expiry_hours.get(tier, 24)
        now = datetime.now(timezone.utc)

        return ApprovalRequest(
            correlation_id=request.correlation_id,
            expires_at=now + timedelta(hours=hours),
            tier=tier,
            required_approvers=required,
            summary=(
                f"EAAP Approval Required ({tier.value})\n"
                f"Request: {request.intent[:200]}\n"
                f"Confidence: {governance.aggregate_confidence:.3f}\n"
                f"Submitted by: {request.submitted_by}"
            ),
            recommendation_ids=[r.recommendation_id for r in recommendations],
            governance_decision_id=governance.decision_id,
            requester_id=request.submitted_by,
            change_request_id=request.change_request_id,
        )

    def _issue_execution_token(
        self,
        request: OrchestrationRequest,
        recommendations: List[DomainRecommendation],
        rollback_plan: Optional[RollbackPlan],
    ) -> Optional[ExecutionToken]:
        """Issue a T0 execution token for automated, zero-approval-required paths."""
        if not recommendations or rollback_plan is None:
            return None

        primary = recommendations[0]

        now = datetime.now(timezone.utc)
        return ExecutionToken(
            correlation_id=request.correlation_id,
            expires_at=now + timedelta(hours=1),
            state=ExecutionState.APPROVED,
            approved_by=["governance-engine/tier0-auto"],
            required_approvers=0,
            authorized_actor=request.submitted_by,
            tenant_id=request.tenant_id,
            allowed_actions=["read", "validate", "report"],  # T0: read-only by default
            target_domain=primary.domain,
            blast_radius=primary.blast_radius,
            rollback_plan_id=rollback_plan.plan_id,
        )

    def _build_approver_summary(
        self,
        approval: Optional[ApprovalRequest],
        governance: GovernanceDecision,
        recommendations: List[DomainRecommendation],
    ) -> Optional[str]:
        if not approval:
            return None
        domains_str = ", ".join(r.domain.value for r in recommendations)
        return (
            f"EAAP Approval Request ({approval.tier.value})\n"
            f"Domains assessed: {domains_str}\n"
            f"Aggregate confidence: {governance.aggregate_confidence:.3f}\n"
            f"Governance verdict: {governance.verdict.value}\n"
            f"Expires: {approval.expires_at.isoformat()}\n"
            f"Governing rules evaluated: {len(governance.rule_evaluations)}\n"
            f"Blocking violations: {len(governance.blocking_rules)}\n"
            f"Warnings: {len(governance.warnings)}"
        )

    def _build_cab_payload(
        self,
        request: OrchestrationRequest,
        governance: GovernanceDecision,
    ) -> Optional[Dict[str, Any]]:
        if not request.change_request_id:
            return None
        return {
            "change_request_id": request.change_request_id,
            "eaap_correlation_id": request.correlation_id,
            "governance_verdict": governance.verdict.value,
            "aggregate_confidence": governance.aggregate_confidence,
            "required_approval_tier": governance.required_approval_tier.value,
            "governing_rules_passed": [
                e.rule.value for e in governance.rule_evaluations
                if e.result.value == "PASS"
            ],
            "governing_rules_failed": [r.value for r in governance.blocking_rules],
            "warnings": governance.warnings,
            "eaap_framework_version": "1.0.0",
        }
