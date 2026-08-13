import { AlertTriangle, CheckCircle2, XCircle } from 'lucide-react';
import clsx from 'clsx';
import type { GovernanceVerdict } from '../types/eaap';

const CONFIG: Record<
  GovernanceVerdict,
  {
    label: string;
    icon: typeof CheckCircle2;
    cls: string;
  }
> = {
  PROCEED: {
    label: 'Proceed',
    icon: CheckCircle2,
    cls: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  },
  ESCALATE: {
    label: 'Escalate',
    icon: AlertTriangle,
    cls: 'border-amber-200 bg-amber-50 text-amber-800',
  },
  BLOCK: {
    label: 'Blocked',
    icon: XCircle,
    cls: 'border-rose-200 bg-rose-50 text-rose-700',
  },
};

export function GovernanceVerdictBadge({
  verdict,
  size = 'md',
}: {
  verdict: GovernanceVerdict;
  size?: 'sm' | 'md' | 'lg';
}) {
  const { label, icon: Icon, cls } = CONFIG[verdict];
  return (
    <span
      className={clsx(
        'inline-flex items-center gap-1.5 rounded border font-semibold',
        cls,
        size === 'sm' && 'px-2 py-0.5 text-xs',
        size === 'md' && 'px-2.5 py-1 text-sm',
        size === 'lg' && 'px-3 py-1.5 text-sm',
      )}
    >
      <Icon className={size === 'sm' ? 'h-3 w-3' : 'h-4 w-4'} />
      {label}
    </span>
  );
}

export function VerdictDot({ verdict }: { verdict: GovernanceVerdict }) {
  const colours: Record<GovernanceVerdict, string> = {
    PROCEED: 'bg-emerald-500',
    ESCALATE: 'bg-amber-500',
    BLOCK: 'bg-rose-500',
  };
  return <span className={clsx('inline-block h-2 w-2 shrink-0 rounded-full', colours[verdict])} />;
}
