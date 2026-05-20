"""EAAP canonical enumerations - aligned with EAAP-DEF-001 and EAAP-ARCH-003."""

from enum import Enum


class EvidenceClass(str, Enum):
    """Evidence classification per EAAP-DEF-001 §5.

    EC-1 is highest confidence; EC-5 is lowest.
    """
    VENDOR_SUPPORTED = "EC-1"      # Vendor documentation, official support statement
    FRAMEWORK_SUPPORTED = "EC-2"   # Recognised framework, industry standard
    BEST_PRACTICE = "EC-3"         # Established best practice, community consensus
    HEURISTIC = "EC-4"             # Reasoned inference, expert judgement
    ASSUMPTION = "EC-5"            # Unvalidated assumption, requires explicit flagging


class ApprovalTier(str, Enum):
    """Human approval tiers per EAAP Tiered Human Approval model (EAAP-ARCH-003).

    Tier 0 = fully automated, Tier 3 = senior leadership/CAB required.
    """
    TIER_0 = "T0"   # Automated, no human required; read-only, zero blast radius
    TIER_1 = "T1"   # Single approver; low-impact, reversible
    TIER_2 = "T2"   # Dual approver; medium-impact, partially reversible
    TIER_3 = "T3"   # Senior leadership / CAB; high-impact, irreversible or wide blast radius


class GovernanceVerdict(str, Enum):
    """Governance engine output verdicts per EAAP-ARCH-003 §4 (Orchestration Decision Model)."""
    PROCEED = "PROCEED"
    ESCALATE = "ESCALATE"
    BLOCK = "BLOCK"


class ExecutionPhase(str, Enum):
    """Execution workflow phases per EAAP Plan-Approve-Execute-Audit model."""
    PLAN = "PLAN"
    APPROVE = "APPROVE"
    EXECUTE = "EXECUTE"
    AUDIT = "AUDIT"
    ROLLED_BACK = "ROLLED_BACK"


class ExecutionState(str, Enum):
    """Execution token lifecycle states."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"
    REVOKED = "REVOKED"
    ROLLED_BACK = "ROLLED_BACK"


class DomainType(str, Enum):
    """Domain agent types per EAAP-ARCH-001 §4 (14 referenced agent instances)."""
    NUTANIX = "nutanix"
    VMWARE = "vmware"
    NETAPP = "netapp"
    COMMVAULT = "commvault"
    WINDOWS = "windows"
    RHEL = "rhel"
    NETWORK = "network"
    SECURITY = "security"
    IDENTITY = "identity"
    DATABASE = "database"
    KUBERNETES = "kubernetes"
    AUTOMATION = "automation"
    ORCHESTRATOR = "orchestrator"  # Meta-domain for orchestration layer
    GOVERNANCE = "governance"      # Meta-domain for governance layer


class ConflictResolution(str, Enum):
    """Conflict resolution strategies per EAAP-ARCH-003 §4."""
    MOST_CONSERVATIVE = "MOST_CONSERVATIVE"  # GR-006 default: take least risky path
    ESCALATE = "ESCALATE"                    # Elevate to human arbitration
    BLOCK = "BLOCK"                          # Block execution pending resolution


class GoverningRule(str, Enum):
    """EAAP Governing Rules GR-001 to GR-011 (EAAP-DEF-001-AMD-001 v1.3)."""
    GR_001 = "GR-001"   # Governance before action
    GR_002 = "GR-002"   # Evidence must be classified
    GR_003 = "GR-003"   # Confidence must be quantified
    GR_004 = "GR-004"   # Human approval required above threshold
    GR_005 = "GR-005"   # Conflicts must be resolved before execution
    GR_006 = "GR-006"   # Conservative path when uncertainty exists
    GR_007 = "GR-007"   # Automation Gateway sole execution interface
    GR_008 = "GR-008"   # Immutable audit trail required
    GR_009 = "GR-009"   # Rollback plan required before execution
    GR_010 = "GR-010"   # Domain isolation - no cross-domain contamination
    GR_011 = "GR-011"   # Accountability domains must be named before deployment


class GoverningRuleResult(str, Enum):
    """Result of a governing rule evaluation."""
    PASS = "PASS"
    FAIL = "FAIL"
    WARNING = "WARNING"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class OrchestrationDecision(str, Enum):
    """Orchestrator decision output states per EAAP-ARCH-003 decision flow."""
    PROCEED_AUTOMATED = "PROCEED_AUTOMATED"
    PROCEED_WITH_APPROVAL = "PROCEED_WITH_APPROVAL"
    ESCALATE_CONFIDENCE = "ESCALATE_CONFIDENCE"
    ESCALATE_CONFLICT = "ESCALATE_CONFLICT"
    BLOCK_GOVERNANCE = "BLOCK_GOVERNANCE"
    BLOCK_POLICY = "BLOCK_POLICY"


class AuditEventType(str, Enum):
    """Audit event types for immutable audit trail (GR-008)."""
    REQUEST_RECEIVED = "REQUEST_RECEIVED"
    INTENT_CLASSIFIED = "INTENT_CLASSIFIED"
    DOMAIN_DELEGATED = "DOMAIN_DELEGATED"
    EVIDENCE_EVALUATED = "EVIDENCE_EVALUATED"
    CONFIDENCE_ASSESSED = "CONFIDENCE_ASSESSED"
    CONFLICT_DETECTED = "CONFLICT_DETECTED"
    CONFLICT_RESOLVED = "CONFLICT_RESOLVED"
    GOVERNANCE_EVALUATED = "GOVERNANCE_EVALUATED"
    APPROVAL_REQUESTED = "APPROVAL_REQUESTED"
    APPROVAL_GRANTED = "APPROVAL_GRANTED"
    APPROVAL_REJECTED = "APPROVAL_REJECTED"
    APPROVAL_EXPIRED = "APPROVAL_EXPIRED"
    EXECUTION_STARTED = "EXECUTION_STARTED"
    EXECUTION_COMPLETED = "EXECUTION_COMPLETED"
    EXECUTION_FAILED = "EXECUTION_FAILED"
    ROLLBACK_INITIATED = "ROLLBACK_INITIATED"
    ROLLBACK_COMPLETED = "ROLLBACK_COMPLETED"
    POLICY_VIOLATED = "POLICY_VIOLATED"
    GOVERNING_RULE_FAILED = "GOVERNING_RULE_FAILED"
    TOKEN_ISSUED = "TOKEN_ISSUED"
    TOKEN_REVOKED = "TOKEN_REVOKED"


class BlastRadius(str, Enum):
    """Blast radius classification for execution planning."""
    NONE = "NONE"         # Read-only, no state change
    MINIMAL = "MINIMAL"   # Single resource, fully reversible
    LOCAL = "LOCAL"       # Single service/subsystem, reversible
    DOMAIN = "DOMAIN"     # Single infrastructure domain
    CROSS_DOMAIN = "CROSS_DOMAIN"  # Multiple domains affected
    PLATFORM = "PLATFORM"  # Platform-wide impact


class TrustDomain(str, Enum):
    """Accountability domains per EAAP-DEF-001-AMD-001 Trust Boundary Model."""
    DOMAIN_1_AI_MODEL_RISK = "D1"       # AI Vendor accountability
    DOMAIN_2_DEPLOYMENT_RISK = "D2"     # EAAP Governance Authority accountability
    DOMAIN_3_AI_OPERATIONAL_RISK = "D3" # Platform Operations accountability
