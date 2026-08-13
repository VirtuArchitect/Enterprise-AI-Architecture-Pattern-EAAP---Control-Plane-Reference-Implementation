/**
 * EAAP Control Plane - TypeScript type definitions
 * Mirrors the Python Pydantic models from eaap_shared/models.py
 */

export type EvidenceClass = 'EC-1' | 'EC-2' | 'EC-3' | 'EC-4' | 'EC-5';
export type ApprovalTier = 'T0' | 'T1' | 'T2' | 'T3';
export type GovernanceVerdict = 'PROCEED' | 'ESCALATE' | 'BLOCK';
export type OrchestrationDecision =
  | 'PROCEED_AUTOMATED'
  | 'PROCEED_WITH_APPROVAL'
  | 'ESCALATE_CONFIDENCE'
  | 'ESCALATE_CONFLICT'
  | 'BLOCK_GOVERNANCE'
  | 'BLOCK_POLICY';
export type ExecutionState =
  | 'PENDING' | 'APPROVED' | 'ACTIVE' | 'COMPLETED'
  | 'REJECTED' | 'EXPIRED' | 'REVOKED' | 'ROLLED_BACK';
export type GoverningRule =
  | 'GR-001' | 'GR-002' | 'GR-003' | 'GR-004' | 'GR-005' | 'GR-006'
  | 'GR-007' | 'GR-008' | 'GR-009' | 'GR-010' | 'GR-011';
export type GoverningRuleResult = 'PASS' | 'FAIL' | 'WARNING' | 'NOT_APPLICABLE';
export type BlastRadius = 'NONE' | 'MINIMAL' | 'LOCAL' | 'DOMAIN' | 'CROSS_DOMAIN' | 'PLATFORM';
export type DomainType =
  | 'nutanix' | 'vmware' | 'netapp' | 'commvault' | 'windows'
  | 'rhel' | 'network' | 'security' | 'identity' | 'database'
  | 'kubernetes' | 'automation' | 'orchestrator' | 'governance';

export interface EvidenceItem {
  evidence_id: string;
  evidence_class: EvidenceClass;
  source: string;
  claim: string;
  excerpt?: string;
  confidence_contribution: number;
}

export interface EvidenceBundle {
  bundle_id: string;
  domain: DomainType;
  items: EvidenceItem[];
  aggregate_confidence: number;
  lowest_class: EvidenceClass;
}

export interface GoverningRuleEvaluation {
  rule: GoverningRule;
  result: GoverningRuleResult;
  rationale: string;
  blocking: boolean;
}

export interface GovernanceDecision {
  decision_id: string;
  correlation_id: string;
  evaluated_at: string;
  verdict: GovernanceVerdict;
  rule_evaluations: GoverningRuleEvaluation[];
  blocking_rules: GoverningRule[];
  warnings: string[];
  aggregate_confidence: number;
  confidence_threshold_met: boolean;
  required_approval_tier: ApprovalTier;
  rationale: string;
  conditional_override_applicable: boolean;
}

export interface DomainRecommendation {
  recommendation_id: string;
  domain: DomainType;
  correlation_id: string;
  timestamp: string;
  recommendation: string;
  rationale: string;
  confidence_score: number;
  evidence: EvidenceBundle;
  required_approval_tier: ApprovalTier;
  blast_radius: BlastRadius;
  preconditions: string[];
  rollback_steps: string[];
  contraindications: string[];
  metadata?: Record<string, unknown>;
}

export interface ConflictRecord {
  conflict_id: string;
  correlation_id: string;
  conflicting_domains: DomainType[];
  conflict_description: string;
  conflict_severity: number;
  resolution_strategy: string;
  resolved_at?: string;
}

export interface ExecutionToken {
  token_id: string;
  correlation_id: string;
  tenant_id: string;
  authorized_actor: string;
  issued_at: string;
  expires_at: string;
  state: ExecutionState;
  approved_by: string[];
  required_approvers: number;
  allowed_actions: string[];
  target_domain: DomainType;
  target_resources: string[];
  blast_radius: BlastRadius;
  rollback_plan_id: string;
  issued_for_approval_id?: string;
}

export interface RollbackPlan {
  plan_id: string;
  correlation_id: string;
  created_at: string;
  created_by: string;
  target_domain: DomainType;
  target_resources: string[];
  rollback_steps: string[];
  pre_execution_state_snapshot: Record<string, unknown>;
  automated_rollback_available: boolean;
  manual_intervention_required: boolean;
}

export interface OrchestrationRequest {
  submitted_by: string;
  tenant_id: string;
  intent: string;
  context?: Record<string, unknown>;
  requested_domains?: DomainType[];
  urgency?: 'Low' | 'Medium' | 'High';
  change_request_id?: string;
}

export interface OrchestrationResponse {
  response_id: string;
  correlation_id: string;
  request_id: string;
  generated_at: string;
  decision: OrchestrationDecision;
  governance: GovernanceDecision;
  recommendation: string;
  rationale: string;
  domain_recommendations: DomainRecommendation[];
  conflicts_detected: ConflictRecord[];
  conflicts_resolved: boolean;
  aggregate_confidence: number;
  required_approval_tier: ApprovalTier;
  execution_token?: ExecutionToken;
  rollback_plan?: RollbackPlan;
  summary_for_approver?: string;
  cab_integration_payload?: Record<string, unknown>;
}

export interface OrchestrationHistoryItem {
  correlation_id: string;
  request_id: string;
  submitted_at: string;
  submitted_by: string;
  tenant_id: string;
  intent: string;
  change_request_id?: string;
  generated_at?: string;
  decision?: OrchestrationDecision;
  governance_verdict?: GovernanceVerdict;
  aggregate_confidence?: number;
  required_approval_tier?: ApprovalTier;
}

export interface ApprovalRequest {
  approval_id: string;
  correlation_id: string;
  created_at: string;
  expires_at: string;
  tier: ApprovalTier;
  required_approvers: number;
  summary: string;
  requester_id?: string;
  recommendation_ids?: string[];
  governance_decision_id?: string;
  approved_by: string[];
  rejected_by?: string;
  rejection_reason?: string;
  state: ExecutionState;
  change_request_id?: string;
  orchestration_request?: OrchestrationRequest;
  orchestration_response?: OrchestrationResponse;
}

export interface AuditEvent {
  event_id: string;
  event_type: string;
  correlation_id: string;
  occurred_at: string;
  actor: string;
  tenant_id: string;
  domain?: DomainType;
  payload: Record<string, unknown>;
  verdict?: GovernanceVerdict;
  event_hash?: string;
}

export interface SettingItem {
  key: string;
  label: string;
  value?: string;
  configured: boolean;
  secret: boolean;
  source: 'environment' | 'derived' | 'default';
  description: string;
}

export interface SettingsSection {
  section_id: string;
  title: string;
  description: string;
  items: SettingItem[];
}

export interface IntegrationItem {
  integration_id: string;
  name: string;
  category: string;
  status: 'configured' | 'partial' | 'not_configured';
  capability: string;
  provider?: string;
  endpoint?: string;
  required_keys: string[];
  configured_keys: string[];
  missing_keys: string[];
  secret_keys: string[];
  notes: string;
  editable: boolean;
}

export interface RuntimeSettingsResponse {
  service: string;
  mode: string;
  sections: SettingsSection[];
  integrations: IntegrationItem[];
}
