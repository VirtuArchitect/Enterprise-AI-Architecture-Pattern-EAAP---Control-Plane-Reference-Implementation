import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Clock, Inbox, RefreshCw, XCircle } from 'lucide-react';
import clsx from 'clsx';
import { getPendingApprovals, submitApprovalDecision } from '../api/client';
import type { ApprovalRequest, ApprovalTier } from '../types/eaap';

const TIER_LABEL: Record<ApprovalTier, string> = {
  T0: 'Automated',
  T1: 'Single approver',
  T2: 'Dual approver',
  T3: 'CAB / leadership',
};

function getStored(key: string, fallback: string) {
  if (typeof window === 'undefined') return fallback;
  return localStorage.getItem(key) ?? fallback;
}

function Countdown({ expiresAt }: { expiresAt: string }) {
  const [remaining, setRemaining] = useState('');
  const [urgent, setUrgent] = useState(false);

  useEffect(() => {
    function update() {
      const diff = new Date(expiresAt).getTime() - Date.now();
      if (diff <= 0) {
        setRemaining('Expired');
        setUrgent(true);
        return;
      }
      const hours = Math.floor(diff / 3_600_000);
      const minutes = Math.floor((diff % 3_600_000) / 60_000);
      setRemaining(hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`);
      setUrgent(diff < 3_600_000);
    }
    update();
    const id = setInterval(update, 30_000);
    return () => clearInterval(id);
  }, [expiresAt]);

  return (
    <span className={clsx('inline-flex items-center gap-1 text-xs font-semibold', urgent ? 'text-rose-700' : 'text-slate-600')}>
      <Clock className="h-3.5 w-3.5" />
      {remaining}
    </span>
  );
}

function TierBadge({ tier }: { tier: ApprovalTier }) {
  const cls =
    tier === 'T3'
      ? 'border-rose-200 bg-rose-50 text-rose-700'
      : tier === 'T2'
        ? 'border-amber-200 bg-amber-50 text-amber-800'
        : 'border-cyan-200 bg-cyan-50 text-cyan-800';
  return <span className={clsx('rounded border px-2 py-0.5 text-xs font-semibold', cls)}>{tier} - {TIER_LABEL[tier]}</span>;
}

function identityMatches(left?: string, right?: string) {
  return Boolean(left && right && left.trim().toLowerCase() === right.trim().toLowerCase());
}

function requesterFor(approval: ApprovalRequest) {
  if (approval.requester_id) return approval.requester_id;
  const match = approval.summary.match(/Submitted by:\s*([^\n\r]+)/i);
  return match?.[1]?.trim();
}

function ApprovalDetail({
  approval,
  onClose,
}: {
  approval: ApprovalRequest;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const currentUser = getStored('eaap_user', 'approver@enterprise.com');
  const [notes, setNotes] = useState('');
  const alreadyApproved = approval.approved_by.includes(currentUser);
  const requesterId = requesterFor(approval);
  const isRequester = identityMatches(currentUser, requesterId);
  const remainingApprovals = Math.max(approval.required_approvers - approval.approved_by.length, 0);

  const decide = useMutation({
    mutationFn: (decision: 'APPROVED' | 'REJECTED') =>
      submitApprovalDecision(approval.approval_id, decision, currentUser, notes),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['approvals'] });
      onClose();
    },
  });

  return (
    <aside className="panel sticky top-20 max-h-[calc(100vh-6rem)] overflow-auto">
      <div className="panel-header flex items-start justify-between gap-3">
        <div>
          <p className="label">Approval detail</p>
          <h2 className="text-base font-semibold text-slate-950">{approval.change_request_id ?? approval.approval_id}</h2>
        </div>
        <button type="button" className="secondary-button h-8 px-3" onClick={onClose}>Close</button>
      </div>
      <div className="space-y-4 p-4">
        <div className="flex flex-wrap items-center gap-2">
          <TierBadge tier={approval.tier} />
          <Countdown expiresAt={approval.expires_at} />
          <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">
            {approval.approved_by.length}/{approval.required_approvers} approved
          </span>
        </div>

        <div className="rounded border border-slate-200 bg-slate-50 p-3">
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-700">{approval.summary}</p>
        </div>

        <div>
          <p className="label">Recorded approvers</p>
          <div className="mt-2 space-y-2">
            {approval.approved_by.length ? (
              approval.approved_by.map((approver) => (
                <div key={approver} className="flex items-center gap-2 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800">
                  <CheckCircle2 className="h-4 w-4" />
                  {approver}
                </div>
              ))
            ) : (
              <div className="text-sm text-slate-500">No approvals recorded yet.</div>
            )}
          </div>
        </div>

        <label className="block">
          <span className="label">Decision notes</span>
          <textarea
            className="textarea-field mt-2 min-h-24 resize-y"
            value={notes}
            onChange={(event) => setNotes(event.target.value)}
            placeholder="Add rationale, risk acceptance notes, or rejection reason."
          />
        </label>

        {alreadyApproved ? (
          <div className="rounded border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
            You have already approved this request. {remainingApprovals} additional approval(s) required.
          </div>
        ) : isRequester ? (
          <div className="rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            You submitted this request. Separation of duties requires a different approver.
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            <button className="primary-button bg-emerald-600 hover:bg-emerald-700" disabled={decide.isPending} onClick={() => decide.mutate('APPROVED')}>
              <CheckCircle2 className="h-4 w-4" />
              Approve
            </button>
            <button className="danger-button" disabled={decide.isPending || !notes.trim()} onClick={() => decide.mutate('REJECTED')}>
              <XCircle className="h-4 w-4" />
              Reject
            </button>
          </div>
        )}

        {decide.isError && (
          <div className="flex gap-2 rounded border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            {decide.error.message}
          </div>
        )}
      </div>
    </aside>
  );
}

export function ApprovalsPage() {
  const tenantId = getStored('eaap_tenant', 'tenant-default');
  const defaultTier = getStored('eaap_settings_approvalView', 'ALL') as ApprovalTier | 'ALL';
  const [tier, setTier] = useState<ApprovalTier | 'ALL'>(defaultTier);
  const [selected, setSelected] = useState<ApprovalRequest | null>(null);
  const { data: approvals = [], isLoading, refetch } = useQuery({
    queryKey: ['approvals', tenantId],
    queryFn: () => getPendingApprovals(tenantId),
    refetchInterval: 15_000,
  });

  const filtered = tier === 'ALL' ? approvals : approvals.filter((approval) => approval.tier === tier);
  const counts = approvals.reduce(
    (acc: Record<string, number>, approval) => {
      acc[approval.tier] = (acc[approval.tier] ?? 0) + 1;
      return acc;
    },
    { T1: 0, T2: 0, T3: 0 },
  );

  return (
    <div className="mx-auto grid max-w-7xl gap-5 xl:grid-cols-[1fr_420px]">
      <section className="panel overflow-hidden">
        <div className="panel-header flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="label">Queue</p>
            <h2 className="text-base font-semibold text-slate-950">Pending approvals</h2>
            <p className="mt-1 text-xs text-slate-500">Tenant scope: {tenantId}</p>
          </div>
          <div className="flex items-center gap-2">
            {(['ALL', 'T1', 'T2', 'T3'] as const).map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => setTier(item)}
                className={clsx(
                  'h-8 rounded border px-3 text-xs font-semibold',
                  tier === item
                    ? 'border-slate-900 bg-slate-900 text-white'
                    : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50',
                )}
              >
                {item === 'ALL' ? `All ${approvals.length}` : `${item} ${counts[item] ?? 0}`}
              </button>
            ))}
            <button
              type="button"
              className="grid h-8 w-8 place-items-center rounded border border-slate-200 text-slate-500 hover:bg-slate-50"
              onClick={() => refetch()}
              title="Refresh"
              aria-label="Refresh approvals"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
          </div>
        </div>

        {isLoading ? (
          <div className="p-8 text-sm text-slate-500">Loading approvals...</div>
        ) : filtered.length === 0 ? (
          <div className="grid min-h-96 place-items-center p-8 text-center">
            <div>
              <Inbox className="mx-auto h-12 w-12 text-slate-300" />
              <h3 className="mt-3 text-base font-semibold text-slate-950">No pending approvals</h3>
              <p className="mt-1 text-sm text-slate-500">Requests requiring human review will appear here.</p>
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="enterprise-table">
              <thead>
                <tr>
                  <th>Tier</th>
                  <th>Request</th>
                  <th>Approvals</th>
                  <th>Expires</th>
                  <th>State</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((approval) => (
                  <tr
                    key={approval.approval_id}
                    className={clsx('cursor-pointer hover:bg-slate-50', selected?.approval_id === approval.approval_id && 'bg-cyan-50')}
                    onClick={() => setSelected(approval)}
                  >
                    <td><TierBadge tier={approval.tier} /></td>
                    <td>
                      <div className="font-semibold text-slate-950">{approval.change_request_id ?? 'No change ID'}</div>
                      <div className="mt-1 max-w-xl truncate font-mono text-xs text-slate-500">{approval.approval_id}</div>
                    </td>
                    <td>
                      <div className="w-40">
                        <div className="mb-1 flex justify-between text-xs text-slate-500">
                          <span>{approval.approved_by.length}/{approval.required_approvers}</span>
                          <span>{Math.round((approval.approved_by.length / approval.required_approvers) * 100)}%</span>
                        </div>
                        <div className="h-1.5 rounded-full bg-slate-200">
                          <div
                            className="h-1.5 rounded-full bg-cyan-600"
                            style={{ width: `${(approval.approved_by.length / approval.required_approvers) * 100}%` }}
                          />
                        </div>
                      </div>
                    </td>
                    <td><Countdown expiresAt={approval.expires_at} /></td>
                    <td>
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-600">{approval.state}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {selected ? (
        <ApprovalDetail approval={selected} onClose={() => setSelected(null)} />
      ) : (
        <aside className="panel grid min-h-80 place-items-center p-8 text-center">
          <div>
            <CheckCircle2 className="mx-auto h-10 w-10 text-slate-300" />
            <h3 className="mt-3 text-base font-semibold text-slate-950">Select an approval</h3>
            <p className="mt-1 text-sm text-slate-500">Review the summary, quorum, and decision controls.</p>
          </div>
        </aside>
      )}
    </div>
  );
}
