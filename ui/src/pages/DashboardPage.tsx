import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  Activity, Shield, CheckSquare, Database,
  ArrowRight, Server, Zap, Lock
} from 'lucide-react';
import clsx from 'clsx';
import { getOrchestratorHealth, getPendingApprovals } from '../api/client';

function ServiceDot({ healthy }: { healthy: boolean }) {
  return (
    <span className="relative flex h-2 w-2">
      {healthy && (
        <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
      )}
      <span className={clsx(
        'relative inline-flex rounded-full h-2 w-2',
        healthy ? 'bg-emerald-500' : 'bg-red-500',
      )} />
    </span>
  );
}

function StatCard({
  icon: Icon, label, value, sub, accent = 'blue',
}: {
  icon: React.ElementType;
  label: string;
  value: string | number;
  sub?: string;
  accent?: 'blue' | 'green' | 'amber' | 'red';
}) {
  const colours = {
    blue:  { bg: 'bg-blue-500/10',  text: 'text-blue-400',  icon: 'text-blue-400'  },
    green: { bg: 'bg-emerald-500/10', text: 'text-emerald-400', icon: 'text-emerald-400' },
    amber: { bg: 'bg-amber-500/10', text: 'text-amber-400', icon: 'text-amber-400' },
    red:   { bg: 'bg-red-500/10',   text: 'text-red-400',   icon: 'text-red-400'   },
  }[accent];

  return (
    <div className="bg-[#151820] border border-slate-800 rounded-xl p-5">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs text-slate-500 mb-2">{label}</p>
          <p className="text-2xl font-bold text-white">{value}</p>
          {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
        </div>
        <div className={clsx('w-9 h-9 rounded-lg flex items-center justify-center', colours.bg)}>
          <Icon className={clsx('w-4 h-4', colours.icon)} />
        </div>
      </div>
    </div>
  );
}

const RULES = [
  { id: 'GR-001', desc: 'Governance before action',              type: 'Blocking'  },
  { id: 'GR-002', desc: 'Evidence classified (EC-1 to EC-5)',    type: 'Blocking'  },
  { id: 'GR-003', desc: 'Confidence quantified',                 type: 'Blocking'  },
  { id: 'GR-004', desc: 'Human approval above threshold',        type: 'Routing'   },
  { id: 'GR-005', desc: 'Conflicts resolved before execution',   type: 'Blocking'  },
  { id: 'GR-006', desc: 'Conservative path on uncertainty',      type: 'Escalation'},
  { id: 'GR-007', desc: 'Gateway sole execution interface',      type: 'Blocking'  },
  { id: 'GR-008', desc: 'Immutable audit trail',                 type: 'Blocking'  },
  { id: 'GR-009', desc: 'Rollback plan before execution',        type: 'Blocking'  },
  { id: 'GR-010', desc: 'Domain isolation enforced',             type: 'Warning'   },
  { id: 'GR-011', desc: 'Accountability domains named',          type: 'Warning'   },
];

const TYPE_STYLE: Record<string, string> = {
  Blocking:   'bg-red-500/10 text-red-400',
  Routing:    'bg-blue-500/10 text-blue-400',
  Escalation: 'bg-amber-500/10 text-amber-400',
  Warning:    'bg-slate-700 text-slate-400',
};

const THRESHOLDS = [
  { label: 'T0 Automated',       min: 0.85, max: 1.00, colour: '#10b981' },
  { label: 'T1 Single Approver', min: 0.70, max: 0.85, colour: '#f59e0b' },
  { label: 'T2 Dual Approver',   min: 0.55, max: 0.70, colour: '#f97316' },
  { label: 'T3 CAB / Leadership',min: 0.40, max: 0.55, colour: '#ef4444' },
  { label: 'Hard Block',         min: 0.00, max: 0.40, colour: '#7f1d1d' },
];

export function DashboardPage() {
  const { data: health } = useQuery({
    queryKey: ['health'], queryFn: getOrchestratorHealth, refetchInterval: 30_000,
  });
  const { data: approvals = [] } = useQuery({
    queryKey: ['approvals'], queryFn: () => getPendingApprovals(), refetchInterval: 30_000,
  });

  const online = health?.status === 'healthy';
  const t3 = approvals.filter((a: any) => a.tier === 'T3').length;
  const t2 = approvals.filter((a: any) => a.tier === 'T2').length;

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-6">

      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Control Plane</h1>
          <p className="text-sm text-slate-500 mt-0.5">Enterprise AI Architecture Pattern · Governance Dashboard</p>
        </div>
        <Link
          to="/request"
          className="flex items-center gap-2 bg-blue-600 hover:bg-blue-500 text-white text-sm font-medium px-4 py-2 rounded-lg transition-colors"
        >
          New Request <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-4">
        <StatCard icon={Activity}    label="Orchestrator"       value={online ? 'Online' : 'Offline'} sub={health?.version ? `v${health.version}` : '—'} accent={online ? 'green' : 'red'} />
        <StatCard icon={CheckSquare} label="Pending Approvals"  value={approvals.length} sub={`${t3} T3 · ${t2} T2 requiring action`} accent={t3 > 0 ? 'red' : approvals.length > 0 ? 'amber' : 'green'} />
        <StatCard icon={Shield}      label="Governing Rules"    value="GR-001–011" sub="All rules active and enforced" accent="blue" />
        <StatCard icon={Lock}        label="Framework"          value="EAAP v1.0" sub="AMD-001 v1.3 · Trust Boundary Model" accent="blue" />
      </div>

      {/* Services + Thresholds */}
      <div className="grid grid-cols-2 gap-4">

        {/* Service health */}
        <div className="bg-[#151820] border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-300 mb-4">Service Health</h2>
          <div className="space-y-3">
            {[
              { label: 'Orchestrator',       port: 8000, icon: Zap },
              { label: 'Governance Engine',  port: 8001, icon: Shield },
              { label: 'Execution Gateway',  port: 8002, icon: Lock },
              { label: 'Audit Service',      port: 8003, icon: Database },
            ].map(({ label, port, icon: Icon }) => (
              <div key={port} className="flex items-center gap-3">
                <Icon className="w-3.5 h-3.5 text-slate-600" />
                <span className="flex-1 text-sm text-slate-400">{label}</span>
                <span className="text-xs font-mono text-slate-600">:{port}</span>
                <ServiceDot healthy={online} />
              </div>
            ))}
          </div>
        </div>

        {/* Confidence thresholds */}
        <div className="bg-[#151820] border border-slate-800 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-slate-300 mb-4">Confidence Thresholds</h2>
          <div className="space-y-2.5">
            {THRESHOLDS.map(({ label, min, max, colour }) => (
              <div key={label} className="flex items-center gap-3">
                <div className="w-2 h-2 rounded-full flex-shrink-0" style={{ background: colour }} />
                <span className="flex-1 text-sm text-slate-400">{label}</span>
                <span className="text-xs font-mono text-slate-500">
                  {(min * 100).toFixed(0)}–{(max * 100).toFixed(0)}%
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Governing rules */}
      <div className="bg-[#151820] border border-slate-800 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-slate-300 mb-4">Governing Rules Reference</h2>
        <div className="grid grid-cols-2 gap-x-6 gap-y-2">
          {RULES.map(({ id, desc, type }) => (
            <div key={id} className="flex items-center gap-3 py-1.5">
              <span className="font-mono text-xs font-semibold text-slate-500 w-14 flex-shrink-0">{id}</span>
              <span className="text-sm text-slate-400 flex-1 truncate" title={desc}>{desc}</span>
              <span className={clsx('text-[10px] font-semibold px-1.5 py-0.5 rounded flex-shrink-0', TYPE_STYLE[type])}>
                {type}
              </span>
            </div>
          ))}
        </div>
      </div>

    </div>
  );
}
