import React, { useState, useEffect } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, XCircle, Clock, AlertTriangle, Inbox } from 'lucide-react';
import clsx from 'clsx';
import { getPendingApprovals, submitApprovalDecision } from '../api/client';
import type { ApprovalRequest } from '../types/eaap';

const TIER_CONFIG: Record<string, { label: string; cls: string; border: string }> = {
  T1: { label: 'Tier 1 — Single Approver',    cls: 'bg-blue-500/10 text-blue-400',   border: 'border-blue-500/20'   },
  T2: { label: 'Tier 2 — Dual Approver',      cls: 'bg-amber-500/10 text-amber-400', border: 'border-amber-500/20'  },
  T3: { label: 'Tier 3 — CAB / Leadership',   cls: 'bg-red-500/10 text-red-400',     border: 'border-red-500/20'    },
};

function Countdown({ expiresAt }: { expiresAt: string }) {
  const [remaining, setRemaining] = useState('');
  const [urgent, setUrgent] = useState(false);

  useEffect(() => {
    function update() {
      const diff = new Date(expiresAt).getTime() - Date.now();
      if (diff <= 0) { setRemaining('Expired'); return; }
      const h = Math.floor(diff / 3_600_000);
      const m = Math.floor((diff % 3_600_000) / 60_000);
      const s = Math.floor((diff % 60_000) / 1_000);
      setRemaining(h > 0 ? `${h}h ${m}m` : `${m}m ${s}s`);
      setUrgent(diff < 3_600_000); // < 1 hour
    }
    update();
    const id = setInterval(update, 1000);
    return () => clearInterval(id);
  }, [expiresAt]);

  return (
    <span className={clsx(
      'flex items-center gap-1 text-xs',
      urgent ? 'text-red-400' : 'text-slate-500',
    )}>
      <Clock className="w-3 h-3" />
      {remaining}
    </span>
  );
}

function ApprovalCard({ approval }: { approval: ApprovalRequest }) {
  const qc = useQueryClient();
  const [notes, setNotes] = useState('');
  const tier = TIER_CONFIG[approval.tier] ?? TIER_CONFIG.T1;
  const currentUser = localStorage.getItem('eaap_user') ?? 'approver@enterprise.com';

  const decide = useMutation({
    mutationFn: ({ decision }: { decision: 'APPROVED' | 'REJECTED' }) =>
      submitApprovalDecision(approval.approval_id, decision, currentUser, notes),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['approvals'] }),
  });

  const alreadyApproved = approval.approved_by.includes(currentUser);

  return (
    <div className={clsx(
      'bg-[#151820] border rounded-xl overflow-hidden',
      tier.border,
    )}>
      {/* Header */}
      <div className="px-5 py-4 flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className={clsx('text-xs font-semibold px-2 py-0.5 rounded-full', tier.cls)}>
              {tier.label}
            </span>
            {approval.change_request_id && (
              <span className="text-xs font-mono bg-slate-800 text-slate-400 px-2 py-0.5 rounded">
                {approval.change_request_id}
              </span>
            )}
          </div>
          <p className="text-xs font-mono text-slate-600 truncate">{approval.approval_id}</p>
        </div>
        <div className="flex flex-col items-end gap-1.5 flex-shrink-0">
          <Countdown expiresAt={approval.expires_at} />
          <span className="text-xs text-slate-500">
            {approval.approved_by.length}/{approval.required_approvers} approved
          </span>
        </div>
      </div>

      {/* Progress bar */}
      <div className="px-5 pb-3">
        <div className="h-1 bg-slate-800 rounded-full overflow-hidden">
          <div
            className="h-full bg-blue-500 rounded-full transition-all"
            style={{ width: `${(approval.approved_by.length / approval.required_approvers) * 100}%` }}
          />
        </div>
      </div>

      {/* Summary */}
      <div className="px-5 pb-4">
        <p className="text-sm text-slate-400 whitespace-pre-wrap leading-relaxed line-clamp-6">
          {approval.summary}
        </p>
      </div>

      {/* Action area */}
      {!alreadyApproved ? (
        <div className="px-5 pb-5 pt-1 border-t border-slate-800 space-y-3">
          <textarea
            className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-300 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-blue-500 resize-none"
            rows={2}
            placeholder="Notes (optional for approval, required for rejection)"
            value={notes}
            onChange={e => setNotes(e.target.value)}
          />
          <div className="flex gap-3">
            <button
              className="flex-1 flex items-center justify-center gap-2 bg-emerald-600 hover:bg-emerald-500 disabled:opacity-40 text-white text-sm font-semibold py-2.5 rounded-lg transition-colors"
              disabled={decide.isPending}
              onClick={() => decide.mutate({ decision: 'APPROVED' })}
            >
              <CheckCircle2 className="w-4 h-4" /> Approve
            </button>
            <button
              className="flex-1 flex items-center justify-center gap-2 bg-red-600/80 hover:bg-red-600 disabled:opacity-40 text-white text-sm font-semibold py-2.5 rounded-lg transition-colors"
              disabled={decide.isPending || !notes.trim()}
              onClick={() => decide.mutate({ decision: 'REJECTED' })}
            >
              <XCircle className="w-4 h-4" /> Reject
            </button>
          </div>
          {decide.isError && (
            <p className="text-xs text-red-400 flex items-center gap-1">
              <AlertTriangle className="w-3 h-3" /> {decide.error.message}
            </p>
          )}
        </div>
      ) : (
        <div className="px-5 pb-4 pt-1 border-t border-slate-800">
          <p className="text-sm text-emerald-400 flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4" /> Your approval recorded. Waiting for {approval.required_approvers - approval.approved_by.length} more.
          </p>
        </div>
      )}
    </div>
  );
}

export function ApprovalsPage() {
  const [tier, setTier] = useState<string>('');

  const { data: approvals = [], isLoading } = useQuery({
    queryKey: ['approvals'],
    queryFn: () => getPendingApprovals(),
    refetchInterval: 15_000,
  });

  const filtered = tier ? approvals.filter((a: ApprovalRequest) => a.tier === tier) : approvals;
  const counts = { T1: 0, T2: 0, T3: 0 } as Record<string, number>;
  approvals.forEach((a: ApprovalRequest) => { counts[a.tier] = (counts[a.tier] ?? 0) + 1; });

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-5">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Approvals</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Pending human approval requests · auto-refreshes every 15s
          </p>
        </div>
        <span className="text-sm text-slate-500">{approvals.length} pending</span>
      </div>

      {/* Tier filter */}
      <div className="flex items-center gap-2">
        {['', 'T1', 'T2', 'T3'].map(t => (
          <button
            key={t}
            onClick={() => setTier(t)}
            className={clsx(
              'text-xs font-semibold px-3 py-1.5 rounded-full transition-colors',
              tier === t
                ? 'bg-blue-600 text-white'
                : 'bg-slate-800 text-slate-400 hover:bg-slate-700',
            )}
          >
            {t === '' ? `All (${approvals.length})` : `${t} (${counts[t] ?? 0})`}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="text-sm text-slate-500 py-12 text-center">Loading…</div>
      ) : filtered.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-20 text-center">
          <Inbox className="w-10 h-10 text-slate-700 mb-3" />
          <p className="text-sm text-slate-500">No pending approvals</p>
          <p className="text-xs text-slate-600 mt-1">New requests requiring human review will appear here</p>
        </div>
      ) : (
        <div className="grid gap-4">
          {filtered.map((ap: ApprovalRequest) => (
            <ApprovalCard key={ap.approval_id} approval={ap} />
          ))}
        </div>
      )}
    </div>
  );
}
