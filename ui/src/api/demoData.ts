import type {
  ApprovalRequest,
  AuditEvent,
  OrchestrationHistoryItem,
  OrchestrationRequest,
  OrchestrationResponse,
  RuntimeSettingsResponse,
} from '../types/eaap';
import type { ServiceHealth, ServiceHealthName } from './client';

const now = new Date('2026-08-23T10:00:00.000Z');
const correlationId = 'demo-correlation-001';
const requestId = 'demo-request-001';

function iso(offsetMinutes = 0) {
  return new Date(now.getTime() + offsetMinutes * 60_000).toISOString();
}

const ruleEvaluations = [
  ['GR-001', 'PASS', 'Governance evaluation completed before any execution.', true],
  ['GR-002', 'PASS', 'Evidence is classified from EC-1 to EC-5.', true],
  ['GR-003', 'PASS', 'Aggregate confidence is quantified.', true],
  ['GR-004', 'WARNING', 'Dual human approval is required for the production change.', false],
  ['GR-005', 'PASS', 'No unresolved cross-domain conflicts remain.', true],
  ['GR-006', 'PASS', 'Conservative approval route selected.', false],
  ['GR-007', 'PASS', 'Execution is restricted to the gateway.', true],
  ['GR-008', 'PASS', 'Audit events are recorded in a tamper-evident chain.', true],
  ['GR-009', 'PASS', 'Rollback plan is present before execution.', true],
  ['GR-010', 'PASS', 'Domain recommendations remain isolated.', false],
  ['GR-011', 'WARNING', 'D2 accountability owner is named for review.', false],
] as const;

export function isDemoMode() {
  const configured = import.meta.env.VITE_EAAP_DEMO_MODE;
  if (configured) return configured === 'true';
  if (typeof window === 'undefined') return false;
  return window.location.hostname === 'virtuarchitect.github.io';
}

export function demoPlatformHealth(): Record<ServiceHealthName, ServiceHealth> {
  return {
    orchestrator: { service: 'eaap-orchestrator', status: 'healthy', version: 'demo' },
    governance: { service: 'eaap-governance', status: 'healthy', version: 'demo' },
    gateway: { service: 'eaap-execution-gateway', status: 'healthy', version: 'demo' },
    audit: { service: 'eaap-audit', status: 'healthy', version: 'demo' },
  };
}

export function demoHealth() {
  return {
    service: 'eaap-orchestrator',
    status: 'healthy',
    version: 'demo',
    eaap_framework_version: '1.0',
    eaap_trust_boundary_model: 'AMD-001 v1.3',
  };
}

export function demoOrchestrationResponse(request?: OrchestrationRequest): OrchestrationResponse {
  const submittedBy = request?.submitted_by ?? 'operator@enterprise.com';
  const tenantId = request?.tenant_id ?? 'tenant-default';
  const intent = request?.intent || 'Assess production Nutanix cluster expansion readiness';
  const changeRequestId = request?.change_request_id ?? 'CHG-DEMO-001';

  return {
    response_id: 'demo-response-001',
    correlation_id: correlationId,
    request_id: requestId,
    generated_at: iso(2),
    decision: 'PROCEED_WITH_APPROVAL',
    governance: {
      decision_id: 'demo-governance-001',
      correlation_id: correlationId,
      evaluated_at: iso(1),
      verdict: 'PROCEED',
      rule_evaluations: ruleEvaluations.map(([rule, result, rationale, blocking]) => ({
        rule,
        result,
        rationale,
        blocking,
      })),
      blocking_rules: [],
      warnings: ['Dual approval required before execution token issuance.'],
      aggregate_confidence: 0.78,
      confidence_threshold_met: true,
      required_approval_tier: 'T2',
      rationale: 'The request is evidence-backed and reversible, but production scope requires dual approval.',
      conditional_override_applicable: false,
    },
    recommendation: [
      `Proceed with approval for: ${intent}`,
      'Validate cluster health, confirm maintenance window, collect rollback evidence, then allow gateway-mediated execution only after approval quorum.',
    ].join('\n\n'),
    rationale: 'Demo mode uses deterministic fixtures to show the EAAP control loop without live backend services.',
    domain_recommendations: [
      {
        recommendation_id: 'demo-rec-nutanix',
        domain: 'nutanix',
        correlation_id: correlationId,
        timestamp: iso(1),
        recommendation: 'Proceed after Prism health checks and capacity validation pass.',
        rationale: 'Cluster health, capacity, and rollback readiness evidence are present in the demo bundle.',
        confidence_score: 0.82,
        evidence: {
          bundle_id: 'demo-evidence-nutanix',
          domain: 'nutanix',
          items: [
            {
              evidence_id: 'demo-ec2-runbook',
              evidence_class: 'EC-2',
              source: 'docs/runbooks/RB-001-platform-startup.md',
              claim: 'Operational readiness checks are required before production-like deployment.',
              confidence_contribution: 0.32,
            },
            {
              evidence_id: 'demo-ec3-health',
              evidence_class: 'EC-3',
              source: 'demo-fixtures/cluster-health.json',
              claim: 'Cluster health and capacity indicators are green in the simulated evidence set.',
              confidence_contribution: 0.5,
            },
          ],
          aggregate_confidence: 0.82,
          lowest_class: 'EC-3',
        },
        required_approval_tier: 'T2',
        blast_radius: 'DOMAIN',
        preconditions: ['Approved change request', 'Healthy cluster', 'Maintenance window confirmed'],
        rollback_steps: ['Stop expansion workflow', 'Restore previous cluster state snapshot', 'Notify CAB'],
        contraindications: ['Active resiliency incident', 'Capacity headroom below policy threshold'],
        metadata: {
          demo_mode: true,
          provenance_status: 'signed-demo-fixture',
          evidence_freshness: 'simulated-current',
        },
      },
    ],
    conflicts_detected: [],
    conflicts_resolved: true,
    aggregate_confidence: 0.78,
    required_approval_tier: 'T2',
    rollback_plan: {
      plan_id: 'demo-rollback-001',
      correlation_id: correlationId,
      created_at: iso(1),
      created_by: submittedBy,
      target_domain: 'nutanix',
      target_resources: ['cluster:CLUSTER-HQ-01'],
      rollback_steps: ['Pause workflow', 'Verify node admission state', 'Restore prior capacity plan'],
      pre_execution_state_snapshot: { cluster: 'CLUSTER-HQ-01', mode: 'demo' },
      automated_rollback_available: false,
      manual_intervention_required: true,
    },
    summary_for_approver: 'Production cluster expansion requires dual approval before token issuance.',
    cab_integration_payload: {
      change_request_id: changeRequestId,
      tenant_id: tenantId,
      approval_tier: 'T2',
      demo_mode: true,
    },
  };
}

export function demoApprovals(): ApprovalRequest[] {
  return [
    {
      approval_id: 'demo-approval-001',
      correlation_id: correlationId,
      created_at: iso(-20),
      expires_at: iso(240),
      tier: 'T2',
      required_approvers: 2,
      summary: 'Demo approval for production Nutanix cluster expansion.\nSubmitted by: operator@enterprise.com',
      requester_id: 'operator@enterprise.com',
      recommendation_ids: ['demo-rec-nutanix'],
      governance_decision_id: 'demo-governance-001',
      approved_by: ['approver.one@enterprise.com'],
      state: 'PENDING',
      change_request_id: 'CHG-DEMO-001',
      orchestration_request: {
        submitted_by: 'operator@enterprise.com',
        tenant_id: 'tenant-default',
        intent: 'Assess production Nutanix cluster expansion readiness',
        urgency: 'Medium',
        change_request_id: 'CHG-DEMO-001',
      },
      orchestration_response: demoOrchestrationResponse(),
    },
  ];
}

export function demoAuditEvents(): AuditEvent[] {
  return [
    ['REQUEST_RECEIVED', -18, 'operator@enterprise.com'],
    ['GOVERNANCE_EVALUATED', -17, 'eaap-governance'],
    ['APPROVAL_REQUESTED', -16, 'eaap-approval-workflow'],
    ['APPROVAL_GRANTED', -12, 'approver.one@enterprise.com'],
    ['TOKEN_ISSUED', -8, 'eaap-approval-workflow'],
    ['EXECUTION_STARTED', -7, 'eaap-execution-gateway'],
    ['EXECUTION_COMPLETED', -6, 'eaap-execution-gateway'],
  ].map(([eventType, minutes, actor], index) => ({
    event_id: `demo-audit-${index + 1}`,
    event_type: String(eventType),
    correlation_id: correlationId,
    occurred_at: iso(Number(minutes)),
    actor: String(actor),
    tenant_id: 'tenant-default',
    domain: index > 0 ? 'nutanix' : undefined,
    payload: { demo_mode: true, sequence: index + 1 },
    verdict: index === 1 ? 'PROCEED' : undefined,
    event_hash: `demo-hash-${index + 1}`.padEnd(64, '0'),
  }));
}

export function demoHistory(): OrchestrationHistoryItem[] {
  return [
    {
      correlation_id: correlationId,
      request_id: requestId,
      submitted_at: iso(-18),
      submitted_by: 'operator@enterprise.com',
      tenant_id: 'tenant-default',
      intent: 'Assess production Nutanix cluster expansion readiness',
      change_request_id: 'CHG-DEMO-001',
      generated_at: iso(2),
      decision: 'PROCEED_WITH_APPROVAL',
      governance_verdict: 'PROCEED',
      aggregate_confidence: 0.78,
      required_approval_tier: 'T2',
    },
  ];
}

export function demoRuntimeSettings(): RuntimeSettingsResponse {
  return {
    service: 'eaap-orchestrator',
    mode: 'static-demo',
    sections: [
      {
        section_id: 'identity',
        title: 'Identity and Access',
        description: 'Demo identity posture.',
        items: [
          {
            key: 'OIDC_ISSUER_URL',
            label: 'OIDC issuer',
            configured: false,
            secret: false,
            source: 'default',
            description: 'Static demo uses browser-local identities only.',
          },
        ],
      },
    ],
    integrations: [],
  };
}
