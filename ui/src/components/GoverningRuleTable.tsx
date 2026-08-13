import { useState } from 'react';
import { AlertTriangle, CheckCircle2, ChevronDown, ChevronRight, Minus, XCircle } from 'lucide-react';
import clsx from 'clsx';
import type { GoverningRuleEvaluation } from '../types/eaap';

const RESULT_CONFIG = {
  PASS: {
    icon: CheckCircle2,
    cls: 'text-emerald-700 bg-emerald-50 border-emerald-200',
    label: 'Pass',
  },
  FAIL: {
    icon: XCircle,
    cls: 'text-rose-700 bg-rose-50 border-rose-200',
    label: 'Fail',
  },
  WARNING: {
    icon: AlertTriangle,
    cls: 'text-amber-800 bg-amber-50 border-amber-200',
    label: 'Warn',
  },
  NOT_APPLICABLE: {
    icon: Minus,
    cls: 'text-slate-600 bg-slate-50 border-slate-200',
    label: 'N/A',
  },
};

const RULE_DESCRIPTIONS: Record<string, string> = {
  'GR-001': 'Governance before action',
  'GR-002': 'Evidence must be classified',
  'GR-003': 'Confidence must be quantified',
  'GR-004': 'Human approval required above threshold',
  'GR-005': 'Conflicts resolved before execution',
  'GR-006': 'Conservative path on uncertainty',
  'GR-007': 'Automation Gateway sole execution interface',
  'GR-008': 'Immutable audit trail required',
  'GR-009': 'Rollback plan required before execution',
  'GR-010': 'Domain isolation enforced',
  'GR-011': 'Accountability domains named',
};

export function GoverningRuleTable({ evaluations }: { evaluations: GoverningRuleEvaluation[] }) {
  const [expanded, setExpanded] = useState<string | null>(null);
  const ordered = [
    ...evaluations.filter((item) => item.result === 'FAIL'),
    ...evaluations.filter((item) => item.result === 'WARNING'),
    ...evaluations.filter((item) => item.result === 'PASS' || item.result === 'NOT_APPLICABLE'),
  ];

  return (
    <div className="overflow-hidden rounded border border-slate-200">
      <table className="enterprise-table">
        <thead>
          <tr>
            <th className="w-24">Rule</th>
            <th>Status</th>
            <th>Control</th>
            <th className="w-24">Blocking</th>
            <th className="w-10" />
          </tr>
        </thead>
        <tbody>
          {ordered.map((ev) => {
            const cfg = RESULT_CONFIG[ev.result];
            const Icon = cfg.icon;
            const isExpanded = expanded === ev.rule;
            return (
              <>
                <tr key={ev.rule} className={clsx(ev.result === 'FAIL' && 'bg-rose-50/40')}>
                  <td className="font-mono font-semibold text-slate-950">{ev.rule}</td>
                  <td>
                    <span className={clsx('inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold', cfg.cls)}>
                      <Icon className="h-3 w-3" />
                      {cfg.label}
                    </span>
                  </td>
                  <td className="text-slate-700">{RULE_DESCRIPTIONS[ev.rule] ?? ev.rule}</td>
                  <td>
                    {ev.blocking ? (
                      <span className="rounded bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">Yes</span>
                    ) : (
                      <span className="text-xs text-slate-500">No</span>
                    )}
                  </td>
                  <td>
                    <button
                      type="button"
                      onClick={() => setExpanded(isExpanded ? null : ev.rule)}
                      className="grid h-7 w-7 place-items-center rounded text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                      aria-label={isExpanded ? 'Collapse rationale' : 'Expand rationale'}
                    >
                      {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                    </button>
                  </td>
                </tr>
                {isExpanded && (
                  <tr key={`${ev.rule}-rationale`} className="bg-slate-50">
                    <td />
                    <td colSpan={4} className="text-sm leading-relaxed text-slate-700">
                      {ev.rationale}
                    </td>
                  </tr>
                )}
              </>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
