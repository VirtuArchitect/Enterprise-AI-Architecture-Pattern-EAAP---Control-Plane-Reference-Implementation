import clsx from 'clsx';

function colourClass(pct: number) {
  if (pct >= 85) return 'bg-emerald-600';
  if (pct >= 70) return 'bg-amber-500';
  if (pct >= 55) return 'bg-orange-500';
  if (pct >= 40) return 'bg-rose-500';
  return 'bg-rose-800';
}

function tierLabel(pct: number) {
  if (pct >= 85) return { text: 'T0', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
  if (pct >= 70) return { text: 'T1', cls: 'bg-amber-50 text-amber-800 border-amber-200' };
  if (pct >= 55) return { text: 'T2', cls: 'bg-orange-50 text-orange-700 border-orange-200' };
  if (pct >= 40) return { text: 'T3', cls: 'bg-rose-50 text-rose-700 border-rose-200' };
  return { text: 'Block', cls: 'bg-rose-100 text-rose-900 border-rose-300' };
}

export function ConfidenceBar({
  confidence,
  showLabel = true,
  height = 'sm',
}: {
  confidence: number;
  showLabel?: boolean;
  height?: 'xs' | 'sm' | 'md';
}) {
  const pct = Math.round(confidence * 100);
  const h = { xs: 'h-1', sm: 'h-1.5', md: 'h-2.5' }[height];
  const tier = tierLabel(pct);

  return (
    <div className="flex w-full items-center gap-2.5">
      <div className={clsx('flex-1 overflow-hidden rounded-full bg-slate-200', h)}>
        <div className={clsx('h-full rounded-full', colourClass(pct))} style={{ width: `${pct}%` }} />
      </div>
      {showLabel && (
        <div className="flex shrink-0 items-center gap-1.5">
          <span className="w-9 text-right font-mono text-xs text-slate-700">{pct}%</span>
          <span className={clsx('rounded border px-1.5 py-0.5 text-[10px] font-semibold', tier.cls)}>
            {tier.text}
          </span>
        </div>
      )}
    </div>
  );
}

export function ConfidenceGauge({ confidence }: { confidence: number }) {
  const pct = Math.round(confidence * 100);
  const stroke =
    pct >= 85 ? '#059669' : pct >= 70 ? '#d97706' : pct >= 40 ? '#e11d48' : '#7f1d1d';
  const r = 28;
  const circ = 2 * Math.PI * r;
  const offset = circ - (pct / 100) * circ;

  return (
    <div className="relative flex h-20 w-20 items-center justify-center">
      <svg className="absolute inset-0 h-full w-full -rotate-90" viewBox="0 0 64 64">
        <circle cx="32" cy="32" r={r} fill="none" stroke="#e2e8f0" strokeWidth="6" />
        <circle
          cx="32"
          cy="32"
          r={r}
          fill="none"
          stroke={stroke}
          strokeDasharray={circ}
          strokeDashoffset={offset}
          strokeLinecap="round"
          strokeWidth="6"
        />
      </svg>
      <div className="z-10 text-center">
        <p className="text-lg font-bold leading-none text-slate-950">{pct}</p>
        <p className="mt-0.5 text-[9px] uppercase text-slate-500">confidence</p>
      </div>
    </div>
  );
}
