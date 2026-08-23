/**
 * EAAP Control Plane - API client
 * Typed wrappers around each service endpoint.
 */

import axios from 'axios';
import type {
  ApprovalRequest,
  AuditEvent,
  OrchestrationHistoryItem,
  OrchestrationRequest,
  OrchestrationResponse,
  RuntimeSettingsResponse,
} from '../types/eaap';
import {
  demoApprovals,
  demoAuditEvents,
  demoHealth,
  demoHistory,
  demoOrchestrationResponse,
  demoPlatformHealth,
  demoRuntimeSettings,
  isDemoMode,
} from './demoData';

const ORCHESTRATOR_URL = import.meta.env.VITE_ORCHESTRATOR_URL ?? '/api/orchestrate';
const GOVERNANCE_URL = import.meta.env.VITE_GOVERNANCE_URL ?? '/api/governance';
const GATEWAY_URL = import.meta.env.VITE_GATEWAY_URL ?? '/api/gateway';
const AUDIT_URL = import.meta.env.VITE_AUDIT_URL ?? '/api/audit';
const APPROVAL_URL = import.meta.env.VITE_APPROVAL_URL ?? '/api/approval';

const orchestrator = axios.create({ baseURL: ORCHESTRATOR_URL });
const governance = axios.create({ baseURL: GOVERNANCE_URL });
const gateway = axios.create({ baseURL: GATEWAY_URL });
const audit = axios.create({ baseURL: AUDIT_URL });
const approval = axios.create({ baseURL: APPROVAL_URL });

/** Inject JWT token from localStorage into all requests */
[orchestrator, governance, gateway, audit, approval].forEach((client) => {
  client.interceptors.request.use((config) => {
    const token = localStorage.getItem('eaap_jwt');
    if (token) config.headers.Authorization = `Bearer ${token}`;
    const user = localStorage.getItem('eaap_user') ?? 'operator@enterprise.com';
    const tenant = localStorage.getItem('eaap_tenant') ?? 'tenant-default';
    const roles = localStorage.getItem('eaap_roles') ?? 'orchestrator-user';
    config.headers['X-EAAP-User'] = user;
    config.headers['X-EAAP-Tenant'] = tenant;
    config.headers['X-EAAP-Roles'] = roles;
    return config;
  });
});

// ── Orchestrator ─────────────────────────────────────────────────────────

export async function submitRequest(
  req: OrchestrationRequest,
  correlationId?: string,
): Promise<OrchestrationResponse> {
  if (isDemoMode()) return demoOrchestrationResponse(req);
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
  tenantId?: string,
): Promise<OrchestrationResponse> {
  if (isDemoMode()) return demoOrchestrationResponse();
  const params = tenantId ? { tenant_id: tenantId } : {};
  const { data } = await orchestrator.get<OrchestrationResponse>(
    `/v1/orchestrate/${correlationId}`,
    { params },
  );
  return data;
}

export async function searchOrchestrationHistory(params: {
  tenant_id: string;
  q?: string;
  limit?: number;
  offset?: number;
}): Promise<OrchestrationHistoryItem[]> {
  if (isDemoMode()) {
    const rows = demoHistory();
    if (!params.q) return rows;
    const query = params.q.toLowerCase();
    return rows.filter((row) => JSON.stringify(row).toLowerCase().includes(query));
  }
  const { data } = await orchestrator.get<OrchestrationHistoryItem[]>(
    '/v1/orchestrate',
    { params },
  );
  return data;
}

export async function getOrchestratorHealth(): Promise<{
  service?: string;
  status: string;
  version?: string;
  eaap_framework_version?: string;
  eaap_trust_boundary_model?: string;
}> {
  if (isDemoMode()) return demoHealth();
  const { data } = await orchestrator.get('/health');
  return data;
}

export type ServiceHealthName = 'orchestrator' | 'governance' | 'gateway' | 'audit';

export interface ServiceHealth {
  service?: string;
  status: 'healthy' | 'unhealthy' | 'unknown' | string;
  version?: string;
  error?: string;
}

const healthClients: Record<ServiceHealthName, typeof orchestrator> = {
  orchestrator,
  governance,
  gateway,
  audit,
};

export async function getPlatformHealth(): Promise<Record<ServiceHealthName, ServiceHealth>> {
  if (isDemoMode()) return demoPlatformHealth();
  const entries = await Promise.all(
    (Object.entries(healthClients) as [ServiceHealthName, typeof orchestrator][]).map(
      async ([name, client]) => {
        try {
          const { data } = await client.get<ServiceHealth>('/health');
          return [name, data] as const;
        } catch (error) {
          const message = error instanceof Error ? error.message : 'Health probe failed';
          return [name, { status: 'unknown', error: message }] as const;
        }
      },
    ),
  );

  return Object.fromEntries(entries) as Record<ServiceHealthName, ServiceHealth>;
}

export async function getRuntimeSettings(): Promise<RuntimeSettingsResponse> {
  if (isDemoMode()) return demoRuntimeSettings();
  const { data } = await orchestrator.get<RuntimeSettingsResponse>('/v1/settings/runtime');
  return data;
}

export async function updateIntegrationSettings(
  integrationId: string,
  values: Record<string, string>,
): Promise<{ integration_id: string; saved_keys: string[]; message: string }> {
  if (isDemoMode()) {
    return { integration_id: integrationId, saved_keys: Object.keys(values), message: 'Demo configuration not persisted.' };
  }
  const { data } = await orchestrator.put(`/v1/settings/integrations/${integrationId}`, { values });
  return data;
}

export async function updateSectionSettings(
  sectionId: string,
  values: Record<string, string>,
): Promise<{ section_id: string; saved_keys: string[]; message: string }> {
  if (isDemoMode()) {
    return { section_id: sectionId, saved_keys: Object.keys(values), message: 'Demo configuration not persisted.' };
  }
  const { data } = await orchestrator.put(`/v1/settings/sections/${sectionId}`, { values });
  return data;
}

// ── Audit ─────────────────────────────────────────────────────────────────

export async function getAuditChain(
  correlationId: string,
  tenantId?: string,
): Promise<AuditEvent[]> {
  if (isDemoMode()) return demoAuditEvents().filter((event) => event.correlation_id === correlationId);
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
  if (isDemoMode()) return demoAuditEvents();
  const { data } = await audit.get<AuditEvent[]>('/v1/audit/events', { params });
  return data;
}

export async function verifyChain(
  correlationId: string,
): Promise<{ integrity: string; violations: unknown[] }> {
  if (isDemoMode()) return { integrity: 'intact', violations: [] };
  const { data } = await audit.post(`/v1/audit/events/${correlationId}/verify`);
  return data;
}

// ── Approval Workflow ─────────────────────────────────────────────────────

export async function getPendingApprovals(
  tenantId?: string,
  tier?: string,
): Promise<ApprovalRequest[]> {
  if (isDemoMode()) return demoApprovals();
  const params = {
    ...(tenantId ? { tenant_id: tenantId } : {}),
    ...(tier ? { tier } : {}),
  };
  const { data } = await approval.get<ApprovalRequest[]>('/v1/approvals/', { params });
  return data;
}

export async function submitApprovalDecision(
  approvalId: string,
  decision: 'APPROVED' | 'REJECTED',
  decidedBy: string,
  notes?: string,
): Promise<ApprovalRequest> {
  if (isDemoMode()) {
    const approval = demoApprovals().find((item) => item.approval_id === approvalId) ?? demoApprovals()[0];
    return {
      ...approval,
      state: decision,
      approved_by: decision === 'APPROVED'
        ? Array.from(new Set([...approval.approved_by, decidedBy]))
        : approval.approved_by,
      rejected_by: decision === 'REJECTED' ? decidedBy : approval.rejected_by,
      rejection_reason: decision === 'REJECTED' ? notes : approval.rejection_reason,
    };
  }
  const { data } = await approval.post<ApprovalRequest>(
    `/v1/approvals/${approvalId}/decide`,
    { approval_id: approvalId, decided_by: decidedBy, decision, notes },
  );
  return data;
}
