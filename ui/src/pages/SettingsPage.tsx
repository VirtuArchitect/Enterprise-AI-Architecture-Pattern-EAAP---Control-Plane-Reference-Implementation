import { useEffect, useMemo, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Check,
  Database,
  Edit3,
  EyeOff,
  GitBranch,
  HelpCircle,
  Info,
  KeyRound,
  LockKeyhole,
  MonitorDot,
  RefreshCw,
  Save,
  ServerCog,
  Shield,
  SlidersHorizontal,
  TicketCheck,
  Trash2,
  UserPlus,
  Users,
  Workflow,
  X,
} from 'lucide-react';
import clsx from 'clsx';

import { getOrchestratorHealth, getRuntimeSettings, updateIntegrationSettings, updateSectionSettings } from '../api/client';
import type { IntegrationItem, SettingItem, SettingsSection } from '../types/eaap';

type OperatorSettings = {
  tenant: string;
  user: string;
  roles: string;
  defaultEnvironment: string;
  defaultUrgency: string;
  approvalView: string;
  historyLimit: string;
};

type LocalUser = {
  id: string;
  displayName: string;
  subject: string;
  tenant: string;
  roles: string[];
};

const DEFAULT_OPERATOR_SETTINGS: OperatorSettings = {
  tenant: 'tenant-default',
  user: 'operator@enterprise.com',
  roles: 'orchestrator-user',
  defaultEnvironment: 'production',
  defaultUrgency: 'Medium',
  approvalView: 'ALL',
  historyLimit: '50',
};

const SECTION_ICONS: Record<string, typeof ServerCog> = {
  services: ServerCog,
  identity: Shield,
  itsm: Workflow,
  evidence: Database,
  rbac: LockKeyhole,
  vendors: SlidersHorizontal,
};

type SettingsTab =
  | 'configuration'
  | 'operator'
  | 'local-users'
  | 'ecosystem'
  | 'services'
  | 'identity'
  | 'rbac'
  | 'itsm'
  | 'evidence'
  | 'vendors'
  | 'about'
  | 'help';

const SETTINGS_TABS: Array<{ id: SettingsTab; label: string }> = [
  { id: 'configuration', label: 'Configuration' },
  { id: 'operator', label: 'Operator Defaults' },
  { id: 'local-users', label: 'Local Users' },
  { id: 'ecosystem', label: 'Enterprise Ecosystem' },
  { id: 'services', label: 'Services' },
  { id: 'identity', label: 'Identity' },
  { id: 'rbac', label: 'RBAC' },
  { id: 'itsm', label: 'ITSM' },
  { id: 'evidence', label: 'Evidence' },
  { id: 'vendors', label: 'Vendors' },
  { id: 'about', label: 'About' },
  { id: 'help', label: 'Help' },
];

const INTEGRATION_ICONS: Record<string, typeof ServerCog> = {
  servicenow: TicketCheck,
  'jira-service-management': TicketCheck,
  siem: Shield,
  cmdb: Database,
  pam: LockKeyhole,
  'secrets-manager': KeyRound,
  gitops: GitBranch,
  cicd: Workflow,
  monitoring: MonitorDot,
  'evidence-store': Database,
  'event-bus': ServerCog,
  'vendor-telemetry': SlidersHorizontal,
};

const LOCAL_USERS_KEY = 'eaap_local_users';
const IDENTITY_UPDATED_EVENT = 'eaap-identity-updated';
const ROLE_OPTIONS = [
  'orchestrator-user',
  'approver-tier1',
  'approver-tier2',
  'approver-tier3',
  'gateway-executor',
  'auditor',
  'platform-admin',
  'security-admin',
];

const DEFAULT_LOCAL_USERS: LocalUser[] = [
  {
    id: 'operator-enterprise',
    displayName: 'Operator',
    subject: 'operator@enterprise.com',
    tenant: 'tenant-default',
    roles: ['orchestrator-user'],
  },
  {
    id: 'approver-enterprise',
    displayName: 'Tier 2 Approver',
    subject: 'approver@enterprise.com',
    tenant: 'tenant-default',
    roles: ['approver-tier2'],
  },
  {
    id: 'admin-enterprise',
    displayName: 'Platform Admin',
    subject: 'admin@enterprise.com',
    tenant: 'tenant-default',
    roles: ['platform-admin'],
  },
];

function readSetting(key: keyof OperatorSettings, fallback: string) {
  if (typeof window === 'undefined') return fallback;
  const mappedKey =
    key === 'tenant' ? 'eaap_tenant' :
      key === 'user' ? 'eaap_user' :
        key === 'roles' ? 'eaap_roles' :
        `eaap_settings_${key}`;
  return localStorage.getItem(mappedKey) ?? fallback;
}

function writeSetting(key: keyof OperatorSettings, value: string) {
  const mappedKey =
    key === 'tenant' ? 'eaap_tenant' :
      key === 'user' ? 'eaap_user' :
        key === 'roles' ? 'eaap_roles' :
        `eaap_settings_${key}`;
  localStorage.setItem(mappedKey, value);
}

function emitIdentityUpdated() {
  window.dispatchEvent(new Event(IDENTITY_UPDATED_EVENT));
}

function makeLocalUserId(subject: string, tenant: string) {
  return `${subject.trim().toLowerCase()}::${tenant.trim().toLowerCase()}`;
}

function readLocalUsers(): LocalUser[] {
  if (typeof window === 'undefined') return DEFAULT_LOCAL_USERS;
  const raw = localStorage.getItem(LOCAL_USERS_KEY);
  if (!raw) return DEFAULT_LOCAL_USERS;
  try {
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return DEFAULT_LOCAL_USERS;
    return parsed
      .filter((item): item is LocalUser => (
        typeof item?.id === 'string'
        && typeof item?.displayName === 'string'
        && typeof item?.subject === 'string'
        && typeof item?.tenant === 'string'
        && Array.isArray(item?.roles)
      ))
      .map((item) => ({
        ...item,
        roles: item.roles.map(String).filter(Boolean),
      }));
  } catch {
    return DEFAULT_LOCAL_USERS;
  }
}

function writeLocalUsers(users: LocalUser[]) {
  localStorage.setItem(LOCAL_USERS_KEY, JSON.stringify(users));
}

function StatusPill({ configured }: { configured: boolean }) {
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold',
        configured
          ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
          : 'border-slate-200 bg-slate-50 text-slate-500',
      )}
    >
      {configured ? <Check className="h-3 w-3" /> : <X className="h-3 w-3" />}
      {configured ? 'Configured' : 'Unset'}
    </span>
  );
}

function IntegrationStatus({ status }: { status: IntegrationItem['status'] }) {
  const label = status === 'configured' ? 'Configured' : status === 'partial' ? 'Partial' : 'Not configured';
  const cls = {
    configured: 'border-emerald-200 bg-emerald-50 text-emerald-700',
    partial: 'border-amber-200 bg-amber-50 text-amber-800',
    not_configured: 'border-slate-200 bg-slate-50 text-slate-500',
  }[status];
  return <span className={clsx('rounded border px-2 py-0.5 text-xs font-semibold', cls)}>{label}</span>;
}

function IntegrationCard({
  integration,
  onEdit,
}: {
  integration: IntegrationItem;
  onEdit: (integration: IntegrationItem) => void;
}) {
  const Icon = INTEGRATION_ICONS[integration.integration_id] ?? ServerCog;
  return (
    <article className="rounded border border-slate-200 bg-white p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex min-w-0 items-start gap-3">
          <div className="grid h-10 w-10 shrink-0 place-items-center rounded border border-slate-200 bg-slate-50 text-slate-600">
            <Icon className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-slate-950">{integration.name}</h3>
              <IntegrationStatus status={integration.status} />
            </div>
            <div className="mt-1 text-xs font-semibold uppercase text-slate-500">{integration.category}</div>
          </div>
        </div>
        <button
          type="button"
          className="secondary-button h-8 px-2"
          onClick={() => onEdit(integration)}
          title={`Edit ${integration.name}`}
          aria-label={`Edit ${integration.name}`}
        >
          <Edit3 className="h-4 w-4" />
        </button>
      </div>
      <p className="mt-3 text-sm leading-6 text-slate-600">{integration.capability}</p>
      <div className="mt-3 grid gap-2 text-xs">
        <div>
          <span className="font-semibold text-slate-500">Provider:</span>{' '}
          <span className="text-slate-800">{integration.provider || 'Not selected'}</span>
        </div>
        <div>
          <span className="font-semibold text-slate-500">Endpoint:</span>{' '}
          <span className="break-all font-mono text-slate-700">{integration.endpoint || 'Not set'}</span>
        </div>
        <div className="flex flex-wrap gap-1">
          {integration.configured_keys.slice(0, 4).map((key) => (
            <span key={key} className="rounded bg-emerald-50 px-1.5 py-0.5 font-mono text-[11px] text-emerald-700">{key}</span>
          ))}
          {integration.configured_keys.length > 4 && (
            <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-500">+{integration.configured_keys.length - 4}</span>
          )}
        </div>
      </div>
      <p className="mt-3 border-t border-slate-100 pt-3 text-xs leading-5 text-slate-500">{integration.notes}</p>
    </article>
  );
}

function IntegrationEditor({
  integration,
  onClose,
}: {
  integration: IntegrationItem;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const initialValues = useMemo(() => {
    const values: Record<string, string> = {};
    integration.required_keys.forEach((key) => {
      if (key === 'ITSM_PROVIDER') {
        values[key] = integration.integration_id === 'servicenow' ? 'servicenow' : 'jira';
      } else if (key.endsWith("_PROVIDER")) {
        values[key] = integration.provider ?? '';
      } else if (
        key.endsWith("_URL")
        || key.endsWith("_REPO_URL")
        || key === 'OTEL_EXPORTER_OTLP_ENDPOINT'
      ) {
        values[key] = integration.endpoint ?? '';
      } else {
        values[key] = '';
      }
    });
    return values;
  }, [integration]);
  const [values, setValues] = useState(initialValues);

  useEffect(() => setValues(initialValues), [initialValues]);

  const mutation = useMutation({
    mutationFn: () => updateIntegrationSettings(integration.integration_id, values),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['runtime-settings'] });
      onClose();
    },
  });

  function setValue(key: string, value: string) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/50 p-4">
      <section className="panel w-full max-w-3xl overflow-hidden">
        <div className="panel-header flex items-start justify-between gap-4">
          <div>
            <p className="label">Edit integration</p>
            <h2 className="text-lg font-semibold text-slate-950">{integration.name}</h2>
            <p className="mt-1 text-sm text-slate-500">{integration.capability}</p>
          </div>
          <button type="button" className="secondary-button h-8 px-2" onClick={onClose} aria-label="Close editor">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="max-h-[70vh] overflow-auto p-5">
          <div className="grid gap-4 md:grid-cols-2">
            {integration.required_keys.map((key) => {
              const secret = integration.secret_keys.includes(key);
              return (
                <label key={key} className="space-y-1">
                  <span className="label">{key}</span>
                  <input
                    className="field"
                    type={secret ? 'password' : 'text'}
                    value={values[key] ?? ''}
                    onChange={(event) => setValue(key, event.target.value)}
                    placeholder={secret && integration.configured_keys.includes(key) ? 'Already configured; leave blank to keep' : ''}
                  />
                </label>
              );
            })}
          </div>
          <div className="mt-4 rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            Secret fields are write-only. Leaving a configured secret blank keeps the existing value.
          </div>
          {mutation.isError && (
            <div className="mt-4 rounded border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
              Failed to save integration configuration.
            </div>
          )}
        </div>
        <div className="flex justify-end gap-2 border-t border-slate-200 p-4">
          <button type="button" className="secondary-button" onClick={onClose}>Cancel</button>
          <button type="button" className="primary-button" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
            <Save className="h-4 w-4" />
            {mutation.isPending ? 'Saving' : 'Save integration'}
          </button>
        </div>
      </section>
    </div>
  );
}

function SectionEditor({
  section,
  onClose,
}: {
  section: SettingsSection;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const initialValues = useMemo(() => {
    const values: Record<string, string> = {};
    section.items.forEach((item) => {
      values[item.key] = item.secret && item.configured ? '' : item.value ?? '';
    });
    return values;
  }, [section]);
  const [values, setValues] = useState(initialValues);

  useEffect(() => setValues(initialValues), [initialValues]);

  const mutation = useMutation({
    mutationFn: () => updateSectionSettings(section.section_id, values),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['runtime-settings'] });
      onClose();
    },
  });

  function setValue(key: string, value: string) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-slate-950/50 p-4">
      <section className="panel w-full max-w-4xl overflow-hidden">
        <div className="panel-header flex items-start justify-between gap-4">
          <div>
            <p className="label">Edit settings</p>
            <h2 className="text-lg font-semibold text-slate-950">{section.title}</h2>
            <p className="mt-1 text-sm text-slate-500">{section.description}</p>
          </div>
          <button type="button" className="secondary-button h-8 px-2" onClick={onClose} aria-label="Close editor">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="max-h-[70vh] overflow-auto p-5">
          <div className="grid gap-4 md:grid-cols-2">
            {section.items.map((item) => (
              <label key={item.key} className="space-y-1">
                <span className="label">{item.label}</span>
                <input
                  className="field"
                  type={item.secret ? 'password' : 'text'}
                  value={values[item.key] ?? ''}
                  onChange={(event) => setValue(item.key, event.target.value)}
                  placeholder={item.secret && item.configured ? 'Already configured; leave blank to keep' : item.key}
                />
                <span className="block text-xs leading-5 text-slate-500">{item.description}</span>
              </label>
            ))}
          </div>
          <div className="mt-4 rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            Environment variables take precedence. Saved values are runtime fallback configuration; secret fields are write-only.
          </div>
          {mutation.isError && (
            <div className="mt-4 rounded border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
              Failed to save section configuration.
            </div>
          )}
        </div>
        <div className="flex justify-end gap-2 border-t border-slate-200 p-4">
          <button type="button" className="secondary-button" onClick={onClose}>Cancel</button>
          <button type="button" className="primary-button" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
            <Save className="h-4 w-4" />
            {mutation.isPending ? 'Saving' : 'Save settings'}
          </button>
        </div>
      </section>
    </div>
  );
}

function SettingRow({ item }: { item: SettingItem }) {
  return (
    <tr>
      <td>
        <div className="font-semibold text-slate-950">{item.label}</div>
        <div className="mt-1 font-mono text-xs text-slate-500">{item.key}</div>
      </td>
      <td className="max-w-md">
        <div className="truncate text-sm text-slate-700">
          {item.secret && item.configured ? (
            <span className="inline-flex items-center gap-2 text-slate-600">
              <EyeOff className="h-4 w-4" />
              secret configured
            </span>
          ) : (
            item.value ?? 'Not set'
          )}
        </div>
        <div className="mt-1 text-xs text-slate-500">{item.description}</div>
      </td>
      <td><StatusPill configured={item.configured} /></td>
      <td className="text-xs uppercase text-slate-500">{item.source}</td>
    </tr>
  );
}

function SettingsSectionPanel({
  section,
  onEdit,
}: {
  section: SettingsSection;
  onEdit: (section: SettingsSection) => void;
}) {
  const Icon = SECTION_ICONS[section.section_id] ?? ServerCog;
  const configured = section.items.filter((item) => item.configured).length;

  return (
    <section className="panel overflow-hidden">
      <div className="panel-header flex items-start justify-between gap-4">
        <div className="flex min-w-0 items-start gap-3">
          <div className="grid h-10 w-10 shrink-0 place-items-center rounded border border-slate-200 bg-slate-50 text-slate-600">
            <Icon className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <p className="label">{section.section_id}</p>
            <h2 className="text-base font-semibold text-slate-950">{section.title}</h2>
            <p className="mt-1 text-sm text-slate-500">{section.description}</p>
          </div>
        </div>
        <span className="rounded border border-slate-200 bg-white px-2 py-1 text-xs font-semibold text-slate-600">
          {configured}/{section.items.length}
        </span>
        <button
          type="button"
          className="secondary-button h-8 px-2"
          onClick={() => onEdit(section)}
          title={`Edit ${section.title}`}
          aria-label={`Edit ${section.title}`}
        >
          <Edit3 className="h-4 w-4" />
        </button>
      </div>
      <div className="overflow-x-auto">
        <table className="enterprise-table">
          <thead>
            <tr>
              <th>Setting</th>
              <th>Runtime value</th>
              <th>Status</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {section.items.map((item) => <SettingRow key={item.key} item={item} />)}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ConfigurationPanel({
  mode,
  sections,
  integrations,
}: {
  mode?: string;
  sections: SettingsSection[];
  integrations: IntegrationItem[];
}) {
  const items = sections.flatMap((section) => section.items);
  const byKey = Object.fromEntries(items.map((item) => [item.key, item]));
  const configured = items.filter((item) => item.configured).length;
  const total = items.length;
  const criticalRows = [
    {
      label: 'Runtime mode',
      value: mode ?? 'Unknown',
      status: Boolean(mode),
      detail: 'Controls whether the platform is running in local, test, or production mode.',
    },
    {
      label: 'Persistence',
      value: byKey.DATABASE_URL?.configured ? 'PostgreSQL configured' : 'Database URL not set',
      status: Boolean(byKey.DATABASE_URL?.configured),
      detail: 'Required for request history, approvals, audit chain, and orchestration state.',
    },
    {
      label: 'Event bus',
      value: byKey.NATS_URL?.value ?? 'NATS not set',
      status: Boolean(byKey.NATS_URL?.configured),
      detail: 'Used for async fan-out/fan-in and audit/event publication.',
    },
    {
      label: 'Identity',
      value: byKey.OIDC_ISSUER_URL?.configured ? 'External IdP configured' : 'Local operator context',
      status: Boolean(byKey.OIDC_ISSUER_URL?.configured),
      detail: 'Production should use AD, Entra ID, LDAP, or OIDC claims.',
    },
    {
      label: 'RBAC',
      value: byKey.EAAP_RBAC_MODE?.value ?? 'advisory',
      status: byKey.EAAP_RBAC_MODE?.configured ?? false,
      detail: 'Maps authenticated users and groups to requester, approver, admin, and auditor roles.',
    },
    {
      label: 'Evidence grounding',
      value: byKey.QDRANT_URL?.value ?? 'Qdrant not set',
      status: Boolean(byKey.QDRANT_URL?.configured),
      detail: 'Required for evidence-backed recommendations and grounded responses.',
    },
  ];

  const categoryCounts = integrations.reduce(
    (acc, integration) => {
      acc[integration.status] += 1;
      return acc;
    },
    { configured: 0, partial: 0, not_configured: 0 },
  );

  return (
    <div className="grid gap-5 xl:grid-cols-[1.1fr_0.9fr]">
      <section className="panel overflow-hidden">
        <div className="panel-header">
          <p className="label">Configuration</p>
          <h2 className="text-base font-semibold text-slate-950">Core runtime posture</h2>
          <p className="mt-1 text-sm text-slate-500">
            These are the platform settings that determine whether the control plane is running as a local PoC or an enterprise-governed service.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="enterprise-table">
            <thead>
              <tr>
                <th>Area</th>
                <th>Current value</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {criticalRows.map((row) => (
                <tr key={row.label}>
                  <td>
                    <div className="font-semibold text-slate-950">{row.label}</div>
                    <div className="mt-1 text-xs text-slate-500">{row.detail}</div>
                  </td>
                  <td className="font-mono text-sm text-slate-700">{row.value}</td>
                  <td><StatusPill configured={row.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <p className="label">Readiness</p>
          <h2 className="text-base font-semibold text-slate-950">Enterprise configuration coverage</h2>
        </div>
        <div className="space-y-4 p-4">
          <div className="rounded border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center justify-between gap-3">
              <span className="text-sm font-semibold text-slate-700">Runtime settings configured</span>
              <span className="font-mono text-sm font-semibold text-slate-950">{configured}/{total}</span>
            </div>
            <div className="mt-3 h-2 rounded-full bg-slate-200">
              <div
                className="h-2 rounded-full bg-cyan-600"
                style={{ width: total ? `${Math.round((configured / total) * 100)}%` : '0%' }}
              />
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded border border-emerald-200 bg-emerald-50 p-3">
              <div className="text-xs font-semibold uppercase text-emerald-700">Configured</div>
              <div className="mt-1 text-xl font-semibold text-emerald-900">{categoryCounts.configured}</div>
            </div>
            <div className="rounded border border-amber-200 bg-amber-50 p-3">
              <div className="text-xs font-semibold uppercase text-amber-800">Partial</div>
              <div className="mt-1 text-xl font-semibold text-amber-950">{categoryCounts.partial}</div>
            </div>
            <div className="rounded border border-slate-200 bg-white p-3">
              <div className="text-xs font-semibold uppercase text-slate-500">Unset</div>
              <div className="mt-1 text-xl font-semibold text-slate-950">{categoryCounts.not_configured}</div>
            </div>
          </div>

          <div className="rounded border border-cyan-200 bg-cyan-50 p-3 text-sm leading-6 text-cyan-950">
            Use the dedicated tabs for detailed edits: Operator Defaults for browser-local values, Enterprise Ecosystem for integration endpoints, Identity/RBAC for access control, and Evidence/Vendors for grounding and telemetry.
          </div>
        </div>
      </section>
    </div>
  );
}

function AboutPanel({
  mode,
  configuredSettings,
  totalSettings,
  integrations,
  health,
}: {
  mode?: string;
  configuredSettings: number;
  totalSettings: number;
  integrations: IntegrationItem[];
  health?: {
    service?: string;
    status: string;
    version?: string;
    eaap_framework_version?: string;
    eaap_trust_boundary_model?: string;
  };
}) {
  const configuredIntegrations = integrations.filter((item) => item.status === 'configured').length;
  const partialIntegrations = integrations.filter((item) => item.status === 'partial').length;
  const facts = [
    ['Service', health?.service ?? 'eaap-orchestrator'],
    ['Service version', health?.version ? `v${health.version}` : 'Unknown'],
    ['Health', health?.status ?? 'Unknown'],
    ['Runtime mode', mode ?? 'Unknown'],
    ['Framework', health?.eaap_framework_version ? `EAAP v${health.eaap_framework_version}` : 'EAAP v1.0'],
    ['Trust boundary', health?.eaap_trust_boundary_model ?? 'AMD-001 v1.3'],
    ['Author / Developer', 'John Goulden'],
    ['Platform ownership', 'EAAP Control Plane design and implementation'],
    ['Settings configured', `${configuredSettings}/${totalSettings}`],
    ['Integrations visible', `${configuredIntegrations} configured, ${partialIntegrations} partial`],
  ];

  return (
    <div className="grid gap-5 xl:grid-cols-[0.85fr_1.15fr]">
      <section className="panel overflow-hidden">
        <div className="panel-header flex items-start gap-3">
          <div className="grid h-10 w-10 shrink-0 place-items-center rounded border border-slate-200 bg-slate-50 text-slate-600">
            <Info className="h-5 w-5" />
          </div>
          <div>
            <p className="label">About</p>
            <h2 className="text-base font-semibold text-slate-950">EAAP Control Plane</h2>
            <p className="mt-1 text-sm text-slate-500">
              Enterprise AI Architecture Pattern control plane for governed automation, evidence-backed decisions, approvals, and auditability.
            </p>
          </div>
        </div>
        <div className="grid gap-3 p-4">
          {facts.map(([label, value]) => (
            <div key={label} className="flex items-center justify-between gap-4 rounded border border-slate-200 bg-slate-50 px-3 py-2">
              <span className="text-sm font-semibold text-slate-600">{label}</span>
              <span className="text-right font-mono text-sm text-slate-950">{value}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <p className="label">Platform scope</p>
          <h2 className="text-base font-semibold text-slate-950">What has been built</h2>
        </div>
        <div className="grid gap-3 p-4 md:grid-cols-2">
          {[
            ['Governed intake', 'Operator intent is classified, routed to domain agents, and evaluated before execution.'],
            ['Approval workflow', 'T1 to T3 approvals are persisted, quorum-based, and block requester self-approval.'],
            ['Evidence grounding', 'Qdrant-backed evidence retrieval is available for recommendation grounding.'],
            ['Audit trail', 'Requests, decisions, approvals, and tokens are appended to the audit event chain.'],
            ['Enterprise settings', 'Identity, RBAC, ITSM, Evidence, Vendors, and ecosystem endpoints are visible and editable.'],
            ['Runtime diagnostics', 'Health, framework version, trust-boundary model, and configuration posture are exposed live.'],
          ].map(([title, detail]) => (
            <div key={title} className="rounded border border-slate-200 p-3">
              <div className="text-sm font-semibold text-slate-950">{title}</div>
              <p className="mt-1 text-sm leading-6 text-slate-600">{detail}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function HelpPanel() {
  const topics = [
    {
      title: 'Submit a governed request',
      detail: 'Use Request Intake, describe the operational intent, set environment and urgency, then submit. The orchestrator returns the governed recommendation and approval route.',
    },
    {
      title: 'Find previous decisions',
      detail: 'Use History Search to search by correlation ID, change request, user, intent, or verdict. Select a row to inspect governance, evidence, and domain recommendations.',
    },
    {
      title: 'Approve safely',
      detail: 'Use Approval Queue for T1 to T3 work. The requester cannot approve or reject their own request, and duplicate approvals do not count toward quorum.',
    },
    {
      title: 'Configure enterprise systems',
      detail: 'Use Settings sections for Identity, RBAC, ITSM, Evidence, Vendors, Services, and Enterprise Ecosystem. Secrets are write-only and masked after saving.',
    },
    {
      title: 'Troubleshoot Network Error',
      detail: 'Check that Docker services are healthy, then confirm the UI points to localhost ports 8000, 8003, and 8004. Refresh runtime settings after service restarts.',
    },
    {
      title: 'When approvals do not appear',
      detail: 'Only T1, T2, and T3 decisions appear in Approval Queue. T0 requests are automated. Also confirm the top-bar tenant matches the request tenant.',
    },
  ];

  return (
    <section className="panel overflow-hidden">
      <div className="panel-header flex items-start gap-3">
        <div className="grid h-10 w-10 shrink-0 place-items-center rounded border border-slate-200 bg-slate-50 text-slate-600">
          <HelpCircle className="h-5 w-5" />
        </div>
        <div>
          <p className="label">Help</p>
          <h2 className="text-base font-semibold text-slate-950">Operator guide</h2>
          <p className="mt-1 text-sm text-slate-500">
            Short guidance for the control-plane workflows and common operational questions.
          </p>
        </div>
      </div>
      <div className="grid gap-4 p-4 md:grid-cols-2 xl:grid-cols-3">
        {topics.map((topic) => (
          <article key={topic.title} className="rounded border border-slate-200 bg-white p-4">
            <h3 className="text-sm font-semibold text-slate-950">{topic.title}</h3>
            <p className="mt-2 text-sm leading-6 text-slate-600">{topic.detail}</p>
          </article>
        ))}
      </div>
      <div className="border-t border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-600">
        For deeper design detail, use the Obsidian vault and repository docs. The UI keeps help concise for day-to-day operators.
      </div>
    </section>
  );
}

function LocalUsersPanel({
  activeUser,
  activeTenant,
  activeRoles,
  onActivate,
}: {
  activeUser: string;
  activeTenant: string;
  activeRoles: string;
  onActivate: (user: LocalUser) => void;
}) {
  const [users, setUsers] = useState<LocalUser[]>(readLocalUsers);
  const [draft, setDraft] = useState({
    displayName: '',
    subject: '',
    tenant: activeTenant,
    roles: ['orchestrator-user'],
  });
  const [message, setMessage] = useState<string | null>(null);

  function persistUsers(nextUsers: LocalUser[]) {
    setUsers(nextUsers);
    writeLocalUsers(nextUsers);
  }

  function toggleRole(role: string) {
    setDraft((current) => ({
      ...current,
      roles: current.roles.includes(role)
        ? current.roles.filter((item) => item !== role)
        : [...current.roles, role],
    }));
  }

  function createUser() {
    const subject = draft.subject.trim();
    const tenant = draft.tenant.trim();
    if (!subject || !tenant || draft.roles.length === 0) {
      setMessage('Subject, tenant, and at least one role are required.');
      return;
    }
    const nextUser: LocalUser = {
      id: makeLocalUserId(subject, tenant),
      displayName: draft.displayName.trim() || subject,
      subject,
      tenant,
      roles: draft.roles,
    };
    persistUsers([
      nextUser,
      ...users.filter((user) => user.id !== nextUser.id),
    ]);
    setDraft({
      displayName: '',
      subject: '',
      tenant,
      roles: ['orchestrator-user'],
    });
    setMessage('Local user saved.');
  }

  function removeUser(userId: string) {
    persistUsers(users.filter((user) => user.id !== userId));
    setMessage('Local user removed.');
  }

  return (
    <div className="grid gap-5 xl:grid-cols-[0.9fr_1.1fr]">
      <section className="panel overflow-hidden">
        <div className="panel-header flex items-start gap-3">
          <div className="grid h-10 w-10 shrink-0 place-items-center rounded border border-slate-200 bg-slate-50 text-slate-600">
            <UserPlus className="h-5 w-5" />
          </div>
          <div>
            <p className="label">Local users</p>
            <h2 className="text-base font-semibold text-slate-950">Create local console user</h2>
            <p className="mt-1 text-sm text-slate-500">
              Local users are browser-only profiles for the development console. Production identity remains OIDC or trusted proxy headers.
            </p>
          </div>
        </div>
        <div className="grid gap-4 p-5">
          <label className="space-y-1">
            <span className="label">Display name</span>
            <input
              className="field"
              value={draft.displayName}
              onChange={(event) => setDraft((current) => ({ ...current, displayName: event.target.value }))}
              placeholder="CAB approver"
            />
          </label>
          <label className="space-y-1">
            <span className="label">User subject</span>
            <input
              className="field"
              value={draft.subject}
              onChange={(event) => setDraft((current) => ({ ...current, subject: event.target.value }))}
              placeholder="approver@enterprise.com"
            />
          </label>
          <label className="space-y-1">
            <span className="label">Tenant</span>
            <input
              className="field"
              value={draft.tenant}
              onChange={(event) => setDraft((current) => ({ ...current, tenant: event.target.value }))}
              placeholder="tenant-default"
            />
          </label>
          <div className="space-y-2">
            <span className="label">Roles</span>
            <div className="grid gap-2 sm:grid-cols-2">
              {ROLE_OPTIONS.map((role) => (
                <label key={role} className="flex min-h-10 items-center gap-2 rounded border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700">
                  <input
                    type="checkbox"
                    checked={draft.roles.includes(role)}
                    onChange={() => toggleRole(role)}
                  />
                  <span className="font-mono text-xs">{role}</span>
                </label>
              ))}
            </div>
          </div>
          {message && (
            <div className="rounded border border-cyan-200 bg-cyan-50 p-3 text-sm text-cyan-950">{message}</div>
          )}
          <button type="button" className="primary-button w-fit" onClick={createUser}>
            <UserPlus className="h-4 w-4" />
            Create local user
          </button>
        </div>
      </section>

      <section className="panel overflow-hidden">
        <div className="panel-header flex items-start gap-3">
          <div className="grid h-10 w-10 shrink-0 place-items-center rounded border border-slate-200 bg-slate-50 text-slate-600">
            <Users className="h-5 w-5" />
          </div>
          <div>
            <p className="label">Active profile</p>
            <h2 className="text-base font-semibold text-slate-950">{activeUser}</h2>
            <p className="mt-1 text-sm text-slate-500">
              {activeTenant} | {activeRoles}
            </p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="enterprise-table">
            <thead>
              <tr>
                <th>User</th>
                <th>Tenant</th>
                <th>Roles</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => {
                const active = user.subject === activeUser && user.tenant === activeTenant;
                return (
                  <tr key={user.id}>
                    <td>
                      <div className="font-semibold text-slate-950">{user.displayName}</div>
                      <div className="mt-1 font-mono text-xs text-slate-500">{user.subject}</div>
                    </td>
                    <td className="font-mono text-xs">{user.tenant}</td>
                    <td>
                      <div className="flex flex-wrap gap-1">
                        {user.roles.map((role) => (
                          <span key={role} className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px] text-slate-700">{role}</span>
                        ))}
                      </div>
                    </td>
                    <td>
                      <div className="flex gap-2">
                        <button type="button" className="secondary-button h-8 px-2" onClick={() => onActivate(user)} disabled={active}>
                          {active ? 'Active' : 'Use'}
                        </button>
                        <button
                          type="button"
                          className="secondary-button h-8 px-2 text-rose-700 hover:bg-rose-50"
                          onClick={() => removeUser(user.id)}
                          aria-label={`Remove ${user.displayName}`}
                          title={`Remove ${user.displayName}`}
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <div className="border-t border-slate-200 bg-slate-50 p-4 text-sm leading-6 text-slate-600">
          Activating a local user sets the console identity headers used by requests, approvals, audit queries, and history searches in local/advisory mode.
        </div>
      </section>
    </div>
  );
}

export function SettingsPage() {
  const [settings, setSettings] = useState<OperatorSettings>(() => ({
    tenant: readSetting('tenant', DEFAULT_OPERATOR_SETTINGS.tenant),
    user: readSetting('user', DEFAULT_OPERATOR_SETTINGS.user),
    roles: readSetting('roles', DEFAULT_OPERATOR_SETTINGS.roles),
    defaultEnvironment: readSetting('defaultEnvironment', DEFAULT_OPERATOR_SETTINGS.defaultEnvironment),
    defaultUrgency: readSetting('defaultUrgency', DEFAULT_OPERATOR_SETTINGS.defaultUrgency),
    approvalView: readSetting('approvalView', DEFAULT_OPERATOR_SETTINGS.approvalView),
    historyLimit: readSetting('historyLimit', DEFAULT_OPERATOR_SETTINGS.historyLimit),
  }));
  const [saved, setSaved] = useState(false);
  const [editingIntegration, setEditingIntegration] = useState<IntegrationItem | null>(null);
  const [editingSection, setEditingSection] = useState<SettingsSection | null>(null);
  const [activeTab, setActiveTab] = useState<SettingsTab>('configuration');

  const { data, isLoading, isError, refetch, isFetching } = useQuery({
    queryKey: ['runtime-settings'],
    queryFn: getRuntimeSettings,
    refetchInterval: 60_000,
  });
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: getOrchestratorHealth,
    refetchInterval: 30_000,
  });

  const totals = useMemo(() => {
    const items = data?.sections.flatMap((section) => section.items) ?? [];
    return {
      configured: items.filter((item) => item.configured).length,
      total: items.length,
      secrets: items.filter((item) => item.secret && item.configured).length,
    };
  }, [data]);

  const integrationTotals = useMemo(() => {
    const integrations = data?.integrations ?? [];
    return {
      configured: integrations.filter((item) => item.status === 'configured').length,
      partial: integrations.filter((item) => item.status === 'partial').length,
      total: integrations.length,
    };
  }, [data]);

  useEffect(() => {
    if (!saved) return;
    const timer = window.setTimeout(() => setSaved(false), 1800);
    return () => window.clearTimeout(timer);
  }, [saved]);

  function update(key: keyof OperatorSettings, value: string) {
    setSettings((current) => ({ ...current, [key]: value }));
  }

  function save() {
    Object.entries(settings).forEach(([key, value]) => {
      writeSetting(key as keyof OperatorSettings, value);
    });
    emitIdentityUpdated();
    setSaved(true);
  }

  function activateLocalUser(user: LocalUser) {
    const nextSettings = {
      ...settings,
      tenant: user.tenant,
      user: user.subject,
      roles: user.roles.join(','),
    };
    setSettings(nextSettings);
    writeSetting('tenant', nextSettings.tenant);
    writeSetting('user', nextSettings.user);
    writeSetting('roles', nextSettings.roles);
    emitIdentityUpdated();
    setSaved(true);
  }

  const sectionsById = useMemo(() => {
    const byId: Record<string, SettingsSection> = {};
    data?.sections.forEach((section) => {
      byId[section.section_id] = section;
    });
    return byId;
  }, [data]);

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <section className="panel overflow-hidden">
        <div className="panel-header flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="label">Configuration</p>
            <h2 className="text-xl font-semibold text-slate-950">Settings</h2>
            <p className="mt-1 text-sm text-slate-500">
              Operator defaults are saved in this browser. Runtime configuration is read from the control plane and masks secrets.
            </p>
          </div>
          <button type="button" className="secondary-button" onClick={() => refetch()} disabled={isFetching}>
            <RefreshCw className={clsx('h-4 w-4', isFetching && 'animate-spin')} />
            Refresh runtime
          </button>
        </div>
        {activeTab === 'configuration' && <div className="grid gap-4 p-5 md:grid-cols-4">
          <div className="rounded border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">Runtime mode</div>
            <div className="mt-2 text-lg font-semibold text-slate-950">{data?.mode ?? 'Unknown'}</div>
          </div>
          <div className="rounded border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">Configured settings</div>
            <div className="mt-2 text-lg font-semibold text-slate-950">{totals.configured}/{totals.total}</div>
          </div>
          <div className="rounded border border-slate-200 bg-slate-50 p-4">
            <div className="text-xs font-semibold uppercase text-slate-500">Visible integrations</div>
            <div className="mt-2 text-lg font-semibold text-slate-950">
              {integrationTotals.configured}+{integrationTotals.partial}/{integrationTotals.total}
            </div>
          </div>
          <div className="rounded border border-slate-200 bg-slate-50 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase text-slate-500">
              <KeyRound className="h-3.5 w-3.5" />
              Secrets present
            </div>
            <div className="mt-2 text-lg font-semibold text-slate-950">{totals.secrets}</div>
          </div>
        </div>}
      </section>

      <nav className="flex gap-2 overflow-x-auto rounded border border-slate-200 bg-white p-2 scrollbar-thin">
        {SETTINGS_TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={clsx(
              'h-9 shrink-0 rounded px-3 text-sm font-semibold transition',
              activeTab === tab.id
                ? 'bg-cyan-600 text-white'
                : 'text-slate-600 hover:bg-slate-100 hover:text-slate-950',
            )}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {activeTab === 'operator' && <section className="panel">
        <div className="panel-header flex items-center justify-between gap-4">
          <div>
            <p className="label">Operator defaults</p>
            <h2 className="text-base font-semibold text-slate-950">Workspace preferences</h2>
          </div>
          <button type="button" className="primary-button" onClick={save}>
            <Save className="h-4 w-4" />
            {saved ? 'Saved' : 'Save'}
          </button>
        </div>
        <div className="grid gap-4 p-5 md:grid-cols-2 xl:grid-cols-3">
          <label className="space-y-1">
            <span className="label">Tenant</span>
            <input className="field" value={settings.tenant} onChange={(event) => update('tenant', event.target.value)} />
          </label>
          <label className="space-y-1">
            <span className="label">User</span>
            <input className="field" value={settings.user} onChange={(event) => update('user', event.target.value)} />
          </label>
          <label className="space-y-1">
            <span className="label">Roles</span>
            <input className="field" value={settings.roles} onChange={(event) => update('roles', event.target.value)} />
          </label>
          <label className="space-y-1">
            <span className="label">Default environment</span>
            <select className="field" value={settings.defaultEnvironment} onChange={(event) => update('defaultEnvironment', event.target.value)}>
              <option value="production">Production</option>
              <option value="staging">Staging</option>
              <option value="development">Development</option>
              <option value="lab">Lab</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="label">Default urgency</span>
            <select className="field" value={settings.defaultUrgency} onChange={(event) => update('defaultUrgency', event.target.value)}>
              <option>Low</option>
              <option>Medium</option>
              <option>High</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="label">Approval queue filter</span>
            <select className="field" value={settings.approvalView} onChange={(event) => update('approvalView', event.target.value)}>
              <option value="ALL">All tiers</option>
              <option value="T1">T1</option>
              <option value="T2">T2</option>
              <option value="T3">T3</option>
            </select>
          </label>
          <label className="space-y-1">
            <span className="label">History result limit</span>
            <input className="field" type="number" min="10" max="100" value={settings.historyLimit} onChange={(event) => update('historyLimit', event.target.value)} />
          </label>
        </div>
      </section>}

      {activeTab === 'local-users' && (
        <LocalUsersPanel
          activeUser={settings.user}
          activeTenant={settings.tenant}
          activeRoles={settings.roles}
          onActivate={activateLocalUser}
        />
      )}

      {isLoading && <div className="panel p-5 text-sm text-slate-500">Loading runtime settings...</div>}
      {isError && <div className="panel border-rose-200 bg-rose-50 p-5 text-sm text-rose-700">Runtime settings are unavailable. Check the orchestrator service.</div>}
      {activeTab === 'configuration' && !isLoading && !isError && (
        <ConfigurationPanel
          mode={data?.mode}
          sections={data?.sections ?? []}
          integrations={data?.integrations ?? []}
        />
      )}
      {activeTab === 'ecosystem' && data?.integrations && (
        <section className="panel overflow-hidden">
          <div className="panel-header">
            <p className="label">Enterprise ecosystem</p>
            <h2 className="text-base font-semibold text-slate-950">Integration visibility</h2>
            <p className="mt-1 text-sm text-slate-500">
              Shows platform touchpoints and whether each integration is configured, partially wired, or still awaiting enterprise connection details.
            </p>
          </div>
          <div className="grid gap-4 p-4 md:grid-cols-2 xl:grid-cols-3">
            {data.integrations.map((integration) => (
              <IntegrationCard
                key={integration.integration_id}
                integration={integration}
                onEdit={setEditingIntegration}
              />
            ))}
          </div>
        </section>
      )}
      {activeTab === 'about' && (
        <AboutPanel
          mode={data?.mode}
          configuredSettings={totals.configured}
          totalSettings={totals.total}
          integrations={data?.integrations ?? []}
          health={health}
        />
      )}
      {activeTab === 'help' && <HelpPanel />}
      {(['services', 'identity', 'rbac', 'itsm', 'evidence', 'vendors'] as SettingsTab[]).includes(activeTab)
        && sectionsById[activeTab]
        && <SettingsSectionPanel section={sectionsById[activeTab]} onEdit={setEditingSection} />}
      {editingIntegration && (
        <IntegrationEditor
          integration={editingIntegration}
          onClose={() => setEditingIntegration(null)}
        />
      )}
      {editingSection && (
        <SectionEditor
          section={editingSection}
          onClose={() => setEditingSection(null)}
        />
      )}
    </div>
  );
}
