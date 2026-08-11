"""EAAP canonical data models - typed Pydantic structures used across all services."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from .enums import (
    ApprovalTier,
    AuditEventType,
    BlastRadius,
    ConflictResolution,
    DomainType,
    EvidenceClass,
    ExecutionState,
    GovernanceVerdict,
    GoverningRule,
    GoverningRuleResult,
    OrchestrationDecision,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------


class EvidenceItem(BaseModel):
    """A single piece of evidence supporting a domain agent recommendation."""

    evidence_id: str = Field(default_factory=_new_id)
    evidence_class: EvidenceClass
    source: str = Field(..., description="Document ID, URL, or system reference")
    claim: str = Field(..., description="The specific claim this evidence supports")
    excerpt: Optional[str] = Field(None, description="Verbatim excerpt from source")
    retrieval_timestamp: datetime = Field(default_factory=_utcnow)
    confidence_contribution: float = Field(
        ..., ge=0.0, le=1.0, description="How much this evidence contributes to overall confidence"
    )


class EvidenceBundle(BaseModel):
    """Aggregated evidence set for a domain agent response."""

    bundle_id: str = Field(default_factory=_new_id)
    domain: DomainType
    items: List[EvidenceItem] = Field(default_factory=list)
    aggregate_confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Weighted aggregate confidence from all evidence items"
    )
    lowest_class: EvidenceClass = Field(
        ..., description="Worst (lowest confidence) evidence class in this bundle"
    )

    @field_validator("lowest_class", mode="before")
    @classmethod
    def derive_lowest_class(cls, v: Any, info: Any) -> Any:
        # Allow explicit override; otherwise computed by callers
        return v


# ---------------------------------------------------------------------------
# Domain Agent Outputs
# ---------------------------------------------------------------------------


class DomainRecommendation(BaseModel):
    """Structured output from a domain agent per EAAP-ARCH-001 §4."""

    recommendation_id: str = Field(default_factory=_new_id)
    domain: DomainType
    correlation_id: str = Field(..., description="Links to originating orchestration request")
    timestamp: datetime = Field(default_factory=_utcnow)

    recommendation: str = Field(..., description="Human-readable recommendation text")
    rationale: str = Field(..., description="Structured rationale for the recommendation")

    confidence_score: float = Field(
        ..., ge=0.0, le=1.0, description="Domain agent confidence in this recommendation"
    )
    evidence: EvidenceBundle

    required_approval_tier: ApprovalTier
    blast_radius: BlastRadius

    preconditions: List[str] = Field(default_factory=list)
    rollback_steps: List[str] = Field(
        default_factory=list, description="Required per GR-009 before any execution token is issued"
    )
    idempotency_key: Optional[str] = Field(None, description="Enables safe re-execution detection")
    contraindications: List[str] = Field(
        default_factory=list,
        description="Conditions under which this recommendation must NOT be executed",
    )
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Conflict Detection
# ---------------------------------------------------------------------------


class ConflictRecord(BaseModel):
    """Detected conflict between domain recommendations."""

    conflict_id: str = Field(default_factory=_new_id)
    correlation_id: str
    detected_at: datetime = Field(default_factory=_utcnow)

    conflicting_domains: List[DomainType]
    conflict_description: str
    conflict_severity: float = Field(..., ge=0.0, le=1.0)

    resolution_strategy: ConflictResolution
    resolution_notes: Optional[str] = None
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None


# ---------------------------------------------------------------------------
# Governance Evaluation
# ---------------------------------------------------------------------------


class GoverningRuleEvaluation(BaseModel):
    """Result of evaluating a single governing rule (GR-001 to GR-011)."""

    rule: GoverningRule
    result: GoverningRuleResult
    rationale: str
    evaluated_at: datetime = Field(default_factory=_utcnow)
    blocking: bool = Field(..., description="If True and result is FAIL, execution is blocked")


class GovernanceDecision(BaseModel):
    """Aggregated governance evaluation result per EAAP-ARCH-003."""

    decision_id: str = Field(default_factory=_new_id)
    correlation_id: str
    evaluated_at: datetime = Field(default_factory=_utcnow)

    verdict: GovernanceVerdict
    rule_evaluations: List[GoverningRuleEvaluation] = Field(default_factory=list)
    blocking_rules: List[GoverningRule] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    aggregate_confidence: float = Field(..., ge=0.0, le=1.0)
    confidence_threshold_met: bool
    required_approval_tier: ApprovalTier

    rationale: str
    conditional_override_applicable: bool = Field(
        False, description="True when Conditional Override escalation path is triggered"
    )


# ---------------------------------------------------------------------------
# Execution Tokens (GR-007, GR-009)
# ---------------------------------------------------------------------------


class ExecutionToken(BaseModel):
    """Time-bound, RBAC-enforced execution authorisation token per EAAP-ARCH execution model."""

    token_id: str = Field(default_factory=_new_id)
    correlation_id: str
    tenant_id: str = Field(..., description="Tenant scope this token is valid for")
    authorized_actor: str = Field(..., description="Only this actor may consume the token")
    issued_at: datetime = Field(default_factory=_utcnow)
    expires_at: datetime = Field(..., description="Token validity window - hard expiry")
    state: ExecutionState = Field(ExecutionState.PENDING)

    approved_by: List[str] = Field(default_factory=list)
    required_approvers: int = Field(1)

    allowed_actions: List[str] = Field(
        ...,
        description="Explicit allowlist of permitted actions (deny by default outside this list)",
    )
    target_domain: DomainType
    target_resources: List[str] = Field(default_factory=list)

    blast_radius: BlastRadius
    rollback_plan_id: str = Field(..., description="Required rollback plan reference (GR-009)")
    issued_for_approval_id: Optional[str] = Field(
        None, description="Approval request that authorized token issuance, if applicable"
    )

    idempotency_key: str = Field(
        default_factory=_new_id, description="Prevents duplicate execution"
    )
    revocation_reason: Optional[str] = None
    revoked_at: Optional[datetime] = None
    revoked_by: Optional[str] = None


# ---------------------------------------------------------------------------
# Orchestration Request / Response
# ---------------------------------------------------------------------------


class OrchestrationRequest(BaseModel):
    """Incoming request to the EAAP Orchestrator."""

    request_id: str = Field(default_factory=_new_id)
    correlation_id: str = Field(default_factory=_new_id)
    submitted_at: datetime = Field(default_factory=_utcnow)
    submitted_by: str = Field(..., description="Authenticated user identity")
    tenant_id: str = Field(..., description="Tenant isolation identifier")

    intent: str = Field(..., description="Natural language or structured intent statement")
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional context, infrastructure state, or prior history",
    )
    requested_domains: Optional[List[DomainType]] = Field(
        None, description="If None, orchestrator classifies and delegates automatically"
    )
    urgency: Optional[str] = Field(
        None, description="Low / Medium / High - informs approval tier routing"
    )
    change_request_id: Optional[str] = Field(
        None, description="ITSM change request reference for CAB integration"
    )


class OrchestrationResponse(BaseModel):
    """Authoritative orchestrator output - a single deterministic recommendation."""

    response_id: str = Field(default_factory=_new_id)
    correlation_id: str
    request_id: str
    generated_at: datetime = Field(default_factory=_utcnow)

    decision: OrchestrationDecision
    governance: GovernanceDecision
    recommendation: str = Field(..., description="Single authoritative recommendation text")
    rationale: str

    domain_recommendations: List[DomainRecommendation] = Field(default_factory=list)
    conflicts_detected: List[ConflictRecord] = Field(default_factory=list)
    conflicts_resolved: bool

    aggregate_confidence: float = Field(..., ge=0.0, le=1.0)
    required_approval_tier: ApprovalTier
    execution_token: Optional[ExecutionToken] = None
    rollback_plan: Optional["RollbackPlan"] = Field(
        None,
        description="Rollback plan bound to the issued execution token, when automation is allowed.",
    )

    summary_for_approver: Optional[str] = Field(
        None, description="Human-readable approval summary for Tier 1+ workflows"
    )
    cab_integration_payload: Optional[Dict[str, Any]] = Field(
        None, description="Structured payload for ITSM/CAB system injection"
    )


# ---------------------------------------------------------------------------
# Audit Events (GR-008 - Immutable Audit Trail)
# ---------------------------------------------------------------------------


class AuditEvent(BaseModel):
    """Immutable audit event - records are append-only and never modified."""

    event_id: str = Field(default_factory=_new_id)
    event_type: AuditEventType
    correlation_id: str
    occurred_at: datetime = Field(default_factory=_utcnow)

    actor: str = Field(..., description="User, service, or system that triggered the event")
    tenant_id: str
    domain: Optional[DomainType] = None

    payload: Dict[str, Any] = Field(
        default_factory=dict, description="Event-specific structured data"
    )
    governing_rules_evaluated: List[GoverningRule] = Field(default_factory=list)
    verdict: Optional[GovernanceVerdict] = None

    previous_event_hash: Optional[str] = Field(
        None, description="Hash of prior event for chain integrity verification"
    )
    event_hash: Optional[str] = Field(
        None, description="SHA-256 hash of this event for immutability"
    )


# ---------------------------------------------------------------------------
# Approval Workflow
# ---------------------------------------------------------------------------


class ApprovalRequest(BaseModel):
    """Request for human approval per tiered approval model."""

    approval_id: str = Field(default_factory=_new_id)
    correlation_id: str
    created_at: datetime = Field(default_factory=_utcnow)
    expires_at: datetime

    tier: ApprovalTier
    required_approvers: int
    approvers_notified: List[str] = Field(default_factory=list)

    summary: str = Field(..., description="Human-readable approval summary")
    recommendation_ids: List[str] = Field(default_factory=list)
    governance_decision_id: str

    approved_by: List[str] = Field(default_factory=list)
    rejected_by: Optional[str] = None
    rejection_reason: Optional[str] = None

    state: ExecutionState = Field(ExecutionState.PENDING)
    change_request_id: Optional[str] = None
    orchestration_request: Optional[OrchestrationRequest] = Field(
        None, description="Original request bound to this approval."
    )
    orchestration_response: Optional[OrchestrationResponse] = Field(
        None, description="Governed response bound to this approval."
    )


class ApprovalDecision(BaseModel):
    """Approver decision on an approval request."""

    approval_id: str
    decided_by: str
    decided_at: datetime = Field(default_factory=_utcnow)
    decision: ExecutionState  # APPROVED or REJECTED
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Rollback Plan (GR-009)
# ---------------------------------------------------------------------------


class RollbackPlan(BaseModel):
    """Mandatory rollback plan - must exist before execution token is issued (GR-009)."""

    plan_id: str = Field(default_factory=_new_id)
    correlation_id: str
    created_at: datetime = Field(default_factory=_utcnow)
    created_by: str

    target_domain: DomainType
    target_resources: List[str]
    pre_execution_state_snapshot: Dict[str, Any] = Field(default_factory=dict)

    rollback_steps: List[str] = Field(default_factory=list)
    estimated_rollback_duration_seconds: Optional[int] = None
    rollback_validation_steps: List[str] = Field(default_factory=list)

    automated_rollback_available: bool = False
    manual_intervention_required: bool = True


# ---------------------------------------------------------------------------
# Policy
# ---------------------------------------------------------------------------


class PolicyViolation(BaseModel):
    """A policy violation detected by the Policy Engine."""

    violation_id: str = Field(default_factory=_new_id)
    correlation_id: str
    detected_at: datetime = Field(default_factory=_utcnow)

    policy_id: str
    policy_name: str
    violation_description: str
    blocking: bool

    domain: Optional[DomainType] = None
    affected_resources: List[str] = Field(default_factory=list)
    remediation_guidance: Optional[str] = None


# ---------------------------------------------------------------------------
# Health / Service Metadata
# ---------------------------------------------------------------------------


class ServiceHealth(BaseModel):
    """Standard health response for all EAAP services."""

    service: str
    version: str
    status: str  # healthy / degraded / unhealthy
    timestamp: datetime = Field(default_factory=_utcnow)
    dependencies: Dict[str, str] = Field(default_factory=dict)
    eaap_framework_version: str = "1.0.0"


class ErrorResponse(BaseModel):
    """Standard error envelope."""

    error_id: str = Field(default_factory=_new_id)
    correlation_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=_utcnow)
    code: str
    message: str
    detail: Optional[str] = None
    governing_rule_violated: Optional[GoverningRule] = None
