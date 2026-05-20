import React, { useState } from 'react';
import { ChevronDown, ChevronRight, CheckCircle2, XCircle, AlertTriangle, Minus } from 'lucide-react';
import clsx from 'clsx';
import type { GoverningRuleEvaluation } from '../types/eaap';

const RESULT_CONFIG = {
  PASS:           { icon: CheckCircle2, cls: 'text-emerald-400', bg: '',                   label: 'Pass'  },
  FAIL:           { icon: XCircle,      cls: 'text-red-400',     bg: 'bg-red-500/5',        label: 'Fail'  },
  WARNING:        { icon: AlertTriangle,cls: 'text-amber-400',   bg: 'bg-amber-500/5',      label: 'Warn'  },
  NOT_APPLICABLE: { icon: Minus,        cls: 'text-slate-600',   bg: '',                    label: 'N/A'   },
};

const RULE_DESCRIPTIONS: Record<string, string> = {
  'GR-001': 'Governance before action',
  'GR-002': 'Evidence must be classified (EC-1–5)',
  'GR-003': 'Confidence must be quantified',
  'GR-004': 'Human approval required above threshold',
  'GR-005': 'Conflicts resolved before execution',
  'GR-006': 'Conservative path when uncertainty exists',
  'GR-007': 'Automation Gateway sole execution interface',
  'GR-008': 'Immutable audit trail required',
  'GR-009': 'Rollback plan required before execution',
  'GR-010': 'Domain isolation enforced',
  'GR-011': 'Accountability domains named before deployment',
};

export function GoverningRuleTable({ evaluations }: { evaluations: GoverningRuleEvaluation[] }) {
  const [expanded, setExpanded] = useState<string | null>(null);

  const fails  = evaluations.filter(e => e.result === 'FAIL');
  const warns  = evaluations.filter(e => e.result === 'WARNING');
  const passes = evaluations.filter(e => e.result === 'PASS' || e.result === 'NOT_APPLICABLE');

  const ordered = [...fails, ...warns, ...passes];

  return (
    <div className="space-y-0.5">
      {ordered.map((ev) => {
        const cfg = RESULT_CONFIG[ev.result];
        const Icon = cfg.icon;
        const isExpanded = expanded === ev.rule;

        return (
          <div key={ev.rule} className={clsx('rounded-lg overflow-hidden', cfg.bg)}>
            <button
              className="w-full flex items-center gap-3 px-4 py-3 hover:bg-slate-800/30 transition-colors text-left"
              onClick={() => setExpanded(isExpanded ? null : ev.rule)}
            >
              <Icon className={clsx('w-4 h-4 flex-shrink-0', cfg.cls)} />
              <span className="font-mono text-sm font-semibold text-slate-300 w-14 flex-shrink-0">
                {ev.rule}
              </span>
              <span className="text-sm text-slate-400 flex-1 truncate">
                {RULE_DESCRIPTIONS[ev.rule] ?? ev.rule}
              </span>
              {ev.blocking && ev.result === 'FAIL' && (
                <span className="text-[10px] font-bold text-red-400 bg-red-500/10 px-2 py-0.5 rounded mr-2">
                  BLOCKING
                </span>
              )}
              {isExpanded
                ? <ChevronDown className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
                : <ChevronRight className="w-3.5 h-3.5 text-slate-500 flex-shrink-0" />
              }
            </button>

            {isExpanded && (
              <div className="px-4 pb-4 pt-1 ml-7">
                <p className="text-sm text-slate-400 leading-relaxed">{ev.rationale}</p>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
