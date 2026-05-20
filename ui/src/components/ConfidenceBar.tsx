import React from 'react';
import clsx from 'clsx';

function colourClass(pct: number) {
  if (pct >= 85) return 'bg-emerald-500';
  if (pct >= 70) return 'bg-amber-400';
  if (pct >= 55) return 'bg-orange-400';
  if (pct >= 40) return 'bg-red-400';
  return 'bg-red-700';
}

function tierLabel(pct: number) {
  if (pct >= 85) return { text: 'Auto', cls: 'bg-emerald-500/10 text-emerald-400' };
  if (pct >= 70) return { text: 'T1',   cls: 'bg-amber-500/10 text-amber-400' };
  if (pct >= 55) return { text: 'T2',   cls: 'bg-orange-500/10 text-orange-400' };
  if (pct >= 40) return { text: 'T3',   cls: 'bg-red-500/10 text-red-400' };
  return { text: 'Block', cls: 'bg-red-900/30 text-red-500' };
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
    <div className="flex items-center gap-2.5 w-full">
      <div className={clsx('flex-1 bg-slate-800 rounded-full overflow-hidden', h)}>
        <div
          className={clsx('h-full rounded-full', colourClass(pct))}
          style={{ width: `${pct}%`, transition: 'width 0.6s ease' }}
        />
      </div>
      {showLabel && (
        <div className="flex items-center gap-1.5 flex-shrink-0">
          <span className="text-xs font-mono text-slate-300 w-8 text-right">{pct}%</span>
          <span className={clsx('text-[10px] font-semibold px-1.5 py-0.5 rounded', tier.cls)}>
            {tier.text}
          </span>
        </div>
      )}
    </div>
  );
}

export function ConfidenceGauge({ confidence }: { confidence: number }) {
  const pct = Math.round(confidence * 100);
  const r = 28;
  const circ = 2 * Math.PI * r;
  const offset = circ - (pct / 100) * circ;
  const stroke = pct >= 85 ? '#10b981' : pct >= 70 ? '#f59e0b' : pct >= 40 ? '#ef4444' : '#7f1d1d';

  return (
    <div className="relative w-20 h-20 flex items-center justify-center">
      <svg className="absolute inset-0 w-full h-full -rotate-90" viewBox="0 0 64 64">
        <circle cx="32" cy="32" r={r} fill="none" stroke="#1e293b" strokeWidth="6" />
        <circle
          cx="32" cy="32" r={r} fill="none"
          stroke={stroke} strokeWidth="6"
          strokeDasharray={circ} strokeDashoffset={offset}
          strokeLinecap="round"
          style={{ transition: 'stroke-dashoffset 0.6s ease' }}
        />
      </svg>
      <div className="z-10 text-center">
        <p className="text-lg font-bold text-white leading-none">{pct}</p>
        <p className="text-[9px] text-slate-500 mt-0.5">conf.</p>
      </div>
    </div>
  );
}
