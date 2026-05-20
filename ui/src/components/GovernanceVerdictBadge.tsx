import React from 'react';
import { CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';
import clsx from 'clsx';
import type { GovernanceVerdict } from '../types/eaap';

const CONFIG: Record<GovernanceVerdict, {
  label: string;
  icon: React.ElementType;
  cls: string;
}> = {
  PROCEED:  { label: 'Proceed',  icon: CheckCircle2, cls: 'bg-emerald-500/10 text-emerald-400 ring-1 ring-emerald-500/30' },
  ESCALATE: { label: 'Escalate', icon: AlertTriangle, cls: 'bg-amber-500/10  text-amber-400  ring-1 ring-amber-500/30'  },
  BLOCK:    { label: 'Blocked',  icon: XCircle,       cls: 'bg-red-500/10    text-red-400    ring-1 ring-red-500/30'    },
};

export function GovernanceVerdictBadge({ verdict, size = 'md' }: { verdict: GovernanceVerdict; size?: 'sm' | 'md' | 'lg' }) {
  const { label, icon: Icon, cls } = CONFIG[verdict];
  return (
    <span className={clsx(
      'inline-flex items-center gap-1.5 font-semibold rounded-full',
      cls,
      size === 'sm' && 'px-2 py-0.5 text-xs',
      size === 'md' && 'px-3 py-1 text-sm',
      size === 'lg' && 'px-4 py-1.5 text-base',
    )}>
      <Icon className={size === 'sm' ? 'w-3 h-3' : 'w-4 h-4'} />
      {label}
    </span>
  );
}

export function VerdictDot({ verdict }: { verdict: GovernanceVerdict }) {
  const colours: Record<GovernanceVerdict, string> = {
    PROCEED: 'bg-emerald-400', ESCALATE: 'bg-amber-400', BLOCK: 'bg-red-400',
  };
  return <span className={clsx('inline-block w-2 h-2 rounded-full flex-shrink-0', colours[verdict])} />;
}
