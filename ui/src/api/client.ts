/**
 * EAAP Control Plane - API client
 * Typed wrappers around each service endpoint.
 */

import axios from 'axios';
import type {
  ApprovalRequest,
  AuditEvent,
  ExecutionToken,
  OrchestrationRequest,
  OrchestrationResponse,
  RollbackPlan,
} from '../types/eaap';

const ORCHESTRATOR_URL = import.meta.env.VITE_ORCHESTRATOR_URL ?? 'http://localhost:8000';
const AUDIT_URL = import.meta.env.VITE_AUDIT_URL ?? 'http://localhost:8003';
const APPROVAL_URL = import.meta.env.VITE_APPROVAL_URL ?? 'http://localhost:8004';

const orchestrator = axios.create({ baseURL: ORCHESTRATOR_URL });
const audit = axios.create({ baseURL: AUDIT_URL });
const approval = axios.create({ baseURL: APPROVAL_URL });

/** Inject JWT token from localStorage into all requests */
[orchestrator, audit, approval].forEach((client) => {
  client.interceptors.request.use((config) => {
    const token = localStorage.getItem('eaap_jwt');
    if (token) config.headers.Authorization = `Bearer ${token}`;
    return config;
  });
});

// ── Orchestrator ─────────────────────────────────────────────────────────

export async function submitRequest(
  req: OrchestrationRequest,
  correlationId?: string,
): Promise<OrchestrationResponse> {
  const headers = correlationId ? { 'X-Correlation-ID': correlationId } : {};
  const { data } = await orchestrator.post<OrchestrationResponse>(
    '/v1/orchestrate/',
    req,
    { headers },
  );
  return data;
}

export async function getOrchestrationResult(
  correlationId: string,
): Promise<OrchestrationResponse> {
  const { data } = await orchestrator.get<OrchestrationResponse>(
    `/v1/orchestrate/${correlationId}`,
  );
  return data;
}

export async function getOrchestratorHealth(): Promise<{ status: string; version?: string }> {
  const { data } = await orchestrator.get('/health');
  return data;
}

// ── Audit ─────────────────────────────────────────────────────────────────

export async function getAuditChain(
  correlationId: string,
  tenantId?: string,
): Promise<AuditEvent[]> {
  const params = tenantId ? { tenant_id: tenantId } : {};
  const { data } = await audit.get<AuditEvent[]>(
    `/v1/audit/events/${correlationId}/chain`,
    { params },
  );
  return data;
}

export async function queryAuditEvents(params: {
  tenant_id: string;
  event_type?: string;
  limit?: number;
  offset?: number;
}): Promise<AuditEvent[]> {
  const { data } = await audit.get<AuditEvent[]>('/v1/audit/events', { params });
  return data;
}

export async function verifyChain(
  correlationId: string,
): Promise<{ integrity: string; violations: unknown[] }> {
  const { data } = await audit.post(`/v1/audit/events/${correlationId}/verify`);
  return data;
}

// ── Approval Workflow ─────────────────────────────────────────────────────

export async function getPendingApprovals(tier?: string): Promise<ApprovalRequest[]> {
  const params = tier ? { tier } : {};
  const { data } = await approval.get<ApprovalRequest[]>('/v1/approvals/', { params });
  return data;
}

export async function submitApprovalDecision(
  approvalId: string,
  decision: 'APPROVED' | 'REJECTED',
  decidedBy: string,
  notes?: string,
): Promise<ApprovalRequest> {
  const { data } = await approval.post<ApprovalRequest>(
    `/v1/approvals/${approvalId}/decide`,
    { approval_id: approvalId, decided_by: decidedBy, decision, notes },
  );
  return data;
}

export async function issueExecutionToken(
  approvalId: string,
): Promise<{ token: ExecutionToken; rollback_plan: RollbackPlan }> {
  const { data } = await approval.post<{ token: ExecutionToken; rollback_plan: RollbackPlan }>(
    `/v1/approvals/${approvalId}/issue-execution-token`,
  );
  return data;
}
