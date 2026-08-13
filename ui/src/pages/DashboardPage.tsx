import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  CheckSquare,
  ChevronRight,
  Database,
  LockKeyhole,
  Server,
  ShieldCheck,
  TimerReset,
} from 'lucide-react';
import clsx from 'clsx';
import { getOrchestratorHealth, getPendingApprovals, getPlatformHealth } from '../api/client';
import type { ServiceHealth, ServiceHealthName } from '../api/client';

const RULES = [
  ['GR-001', 'Governance before action', 'Blocking'],
  ['GR-002', 'Evidence classified', 'Blocking'],
  ['GR-003', 'Confidence quantified', 'Blocking'],
  ['GR-004', 'Human approval routing', 'Routing'],
  ['GR-005', 'Conflict resolution', 'Blocking'],
  ['GR-006', 'Conservative path', 'Escalation'],
  ['GR-007', 'Gateway-only execution', 'Blocking'],
  ['GR-008', 'Immutable audit trail', 'Blocking'],
  ['GR-009', 'Rollback plan required', 'Blocking'],
  ['GR-010', 'Domain isolation', 'Warning'],
  ['GR-011', 'Accountability owners', 'Warning'],
] as const;

const SERVICE_ROWS = [
  ['orchestrator', 'Orchestrator', '8000', 'Request intake and decision synthesis', ShieldCheck],
  ['governance', 'Governance', '8001', 'GR-001 to GR-011 evaluation', LockKeyhole],
  ['gateway', 'Execution Gateway', '8002', 'Token-gated automation interface', Server],
  ['audit', 'Audit', '8003', 'Immutable event chain', Database],
] as const;

const EMPTY_PLATFORM_HEALTH: Partial<Record<ServiceHealthName, ServiceHealth>> = {};

function Kpi({
  label,
  value,
  detail,
  tone = 'slate',
  to,
  actionLabel,
}: {
  label: string;
  value: string | number;
  detail: string;
  tone?: 'slate' | 'green' | 'amber' | 'rose' | 'cyan';
  to?: string;
  actionLabel?: string;
}) {
  const toneClass = {
    slate: 'bg-slate-100 text-slate-700',
    green: 'bg-emerald-50 text-emerald-700',
    amber: 'bg-amber-50 text-amber-800',
    rose: 'bg-rose-50 text-rose-700',
    cyan: 'bg-cyan-50 text-cyan-800',
  }[tone];

  const content = (
    <>
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="label">{label}</p>
          <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-950">{value}</p>
          <p className="mt-1 text-sm text-slate-500">{detail}</p>
        </div>
        <span className={clsx('rounded px-2 py-1 text-xs font-semibold', toneClass)}>Live</span>
      </div>
      {actionLabel && (
        <div className="mt-4 flex items-center gap-1 text-sm font-semibold text-cyan-700">
          {actionLabel}
          <ChevronRight className="h-4 w-4" />
        </div>
      )}
    </>
  );

  if (to) {
    return (
      <Link
        to={to}
        className="panel block p-4 transition hover:border-cyan-300 hover:shadow-md focus:outline-none focus:ring-2 focus:ring-cyan-200"
        aria-label={`${label}: ${value}. ${actionLabel ?? detail}`}
      >
        {content}
      </Link>
    );
  }

  return (
    <div className="panel p-4">
      {content}
    </div>
  );
}

function RuleTag({ type }: { type: string }) {
  const cls =
    type === 'Blocking'
      ? 'bg-rose-50 text-rose-700 border-rose-200'
      : type === 'Routing'
        ? 'bg-cyan-50 text-cyan-800 border-cyan-200'
        : type === 'Escalation'
          ? 'bg-amber-50 text-amber-800 border-amber-200'
          : 'bg-slate-50 text-slate-600 border-slate-200';

  return <span className={clsx('rounded border px-2 py-0.5 text-xs font-medium', cls)}>{type}</span>;
}

export function DashboardPage() {
  const tenantId = typeof window === 'undefined'
    ? 'tenant-default'
    : localStorage.getItem('eaap_tenant') ?? 'tenant-default';
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: getOrchestratorHealth,
    refetchInterval: 30_000,
  });
  const { data: platformHealth = EMPTY_PLATFORM_HEALTH } = useQuery({
    queryKey: ['platform-health'],
    queryFn: getPlatformHealth,
    refetchInterval: 30_000,
  });
  const { data: approvals = [] } = useQuery({
    queryKey: ['approvals', tenantId],
    queryFn: () => getPendingApprovals(tenantId),
    refetchInterval: 30_000,
  });

  const online = health?.status === 'healthy';
  const tierCounts = approvals.reduce(
    (acc: Record<string, number>, approval: any) => {
      acc[approval.tier] = (acc[approval.tier] ?? 0) + 1;
      return acc;
    },
    { T1: 0, T2: 0, T3: 0 },
  );

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <section className="panel overflow-hidden">
        <div className="flex items-center justify-between gap-4 border-b border-slate-200 px-5 py-4">
          <div>
            <p className="label">Operational posture</p>
            <h2 className="mt-1 text-xl font-semibold text-slate-950">Governed automation control room</h2>
          </div>
          <Link to="/request" className="primary-button">
            New request
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
        <div className="grid gap-4 p-5 lg:grid-cols-4">
          <Kpi
            label="Orchestrator"
            value={online ? 'Healthy' : 'Unavailable'}
            detail={health?.version ? `Service version ${health.version}` : 'Awaiting health response'}
            tone={online ? 'green' : 'rose'}
          />
          <Kpi
            label="Pending approvals"
            value={approvals.length}
            detail={`${tierCounts.T3 ?? 0} CAB, ${tierCounts.T2 ?? 0} dual approver`}
            tone={approvals.length > 0 ? 'amber' : 'green'}
            to={approvals.length > 0 ? '/approvals' : undefined}
            actionLabel={approvals.length > 0 ? 'Open approval queue' : undefined}
          />
          <Kpi label="Rule coverage" value="11/11" detail="Governance rules evaluated per request" tone="cyan" />
          <Kpi label="Execution model" value="P-A-E-A" detail="Plan, approve, execute, audit" tone="slate" />
        </div>
      </section>

      <div className="grid gap-5 xl:grid-cols-[1.05fr_0.95fr]">
        <section className="panel">
          <div className="panel-header flex items-center justify-between">
            <div>
              <p className="label">Services</p>
              <h3 className="text-base font-semibold text-slate-950">Platform health</h3>
            </div>
            <span className="inline-flex items-center gap-2 rounded border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700">
              <Activity className="h-3.5 w-3.5" />
              30s refresh
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="enterprise-table">
              <thead>
                <tr>
                  <th>Service</th>
                  <th>Role</th>
                  <th>Port</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {SERVICE_ROWS.map(([id, name, port, role, Icon]) => {
                  const serviceHealth = platformHealth[id];
                  const reachable = serviceHealth?.status === 'healthy';
                  const statusText = serviceHealth ? (reachable ? 'Reachable' : 'Unknown') : 'Checking';

                  return (
                  <tr key={name}>
                    <td>
                      <div className="flex items-center gap-2 font-semibold text-slate-950">
                        <Icon className="h-4 w-4 text-slate-500" />
                        {name}
                      </div>
                    </td>
                    <td>{role}</td>
                    <td className="font-mono text-slate-600">:{port}</td>
                    <td>
                      <span
                        className={clsx(
                          'inline-flex items-center gap-2 rounded border px-2 py-0.5 text-xs font-semibold',
                          reachable
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                            : serviceHealth
                              ? 'border-rose-200 bg-rose-50 text-rose-700'
                              : 'border-slate-200 bg-slate-50 text-slate-600',
                        )}
                        title={serviceHealth?.error}
                      >
                        <span
                          className={clsx(
                            'h-2 w-2 rounded-full',
                            reachable ? 'bg-emerald-500' : serviceHealth ? 'bg-rose-500' : 'bg-slate-400',
                          )}
                        />
                        {statusText}
                      </span>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        <section className="panel">
          <div className="panel-header">
            <p className="label">Thresholds</p>
            <h3 className="text-base font-semibold text-slate-950">Confidence routing</h3>
          </div>
          <div className="space-y-3 p-4">
            {[
              ['T0 Automated', '85-100%', 'No human approval'],
              ['T1 Single approver', '70-84%', 'Low impact, reversible'],
              ['T2 Dual approver', '55-69%', 'Medium operational risk'],
              ['T3 CAB / Leadership', '40-54%', 'High impact or override path'],
              ['Hard block', '0-39%', 'Insufficient evidence'],
            ].map(([label, range, detail]) => (
              <div key={label} className="grid grid-cols-[1fr_82px] gap-3 rounded border border-slate-200 p-3">
                <div>
                  <div className="text-sm font-semibold text-slate-950">{label}</div>
                  <div className="text-xs text-slate-500">{detail}</div>
                </div>
                <div className="text-right font-mono text-sm font-semibold text-slate-700">{range}</div>
              </div>
            ))}
          </div>
        </section>
      </div>

      <section className="panel">
        <div className="panel-header flex items-center justify-between">
          <div>
            <p className="label">Controls</p>
            <h3 className="text-base font-semibold text-slate-950">Governing rules reference</h3>
          </div>
          <span className="inline-flex items-center gap-2 rounded border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-600">
            <TimerReset className="h-3.5 w-3.5" />
            Evaluated per request
          </span>
        </div>
        <div className="grid gap-x-6 gap-y-2 p-4 md:grid-cols-2 xl:grid-cols-3">
          {RULES.map(([rule, label, type]) => (
            <div key={rule} className="flex items-center gap-3 rounded border border-slate-200 px-3 py-2">
              <span className="w-14 shrink-0 font-mono text-xs font-semibold text-slate-500">{rule}</span>
              <span className="min-w-0 flex-1 truncate text-sm text-slate-800">{label}</span>
              <RuleTag type={type} />
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
