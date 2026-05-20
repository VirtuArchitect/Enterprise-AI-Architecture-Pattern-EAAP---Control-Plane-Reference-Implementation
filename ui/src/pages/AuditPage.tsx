import React, { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { format, formatDistanceToNow } from 'date-fns';
import {
  ShieldCheck, ShieldOff, Play, CheckCircle2, XCircle,
  AlertTriangle, Key, FileSearch, Search, Link2, RefreshCw
} from 'lucide-react';
import clsx from 'clsx';
import { queryAuditEvents, getAuditChain, verifyChain } from '../api/client';
import type { AuditEvent } from '../types/eaap';

const EVENT_CONFIG: Record<string, { icon: React.ElementType; colour: string; dot: string }> = {
  REQUEST_RECEIVED:       { icon: FileSearch,   colour: 'text-slate-400',   dot: 'bg-slate-600'   },
  GOVERNANCE_EVALUATED:   { icon: ShieldCheck,  colour: 'text-blue-400',    dot: 'bg-blue-500'    },
  GOVERNING_RULE_FAILED:  { icon: ShieldOff,    colour: 'text-red-400',     dot: 'bg-red-500'     },
  EXECUTION_STARTED:      { icon: Play,         colour: 'text-amber-400',   dot: 'bg-amber-500'   },
  EXECUTION_COMPLETED:    { icon: CheckCircle2, colour: 'text-emerald-400', dot: 'bg-emerald-500' },
  EXECUTION_FAILED:       { icon: XCircle,      colour: 'text-red-400',     dot: 'bg-red-500'     },
  APPROVAL_REQUESTED:     { icon: Key,          colour: 'text-amber-400',   dot: 'bg-amber-500'   },
  APPROVAL_GRANTED:       { icon: CheckCircle2, colour: 'text-emerald-400', dot: 'bg-emerald-500' },
  APPROVAL_REJECTED:      { icon: XCircle,      colour: 'text-red-400',     dot: 'bg-red-500'     },
  ROLLBACK_INITIATED:     { icon: AlertTriangle,colour: 'text-red-400',     dot: 'bg-red-500'     },
  TOKEN_ISSUED:           { icon: Key,          colour: 'text-blue-400',    dot: 'bg-blue-500'    },
  DEFAULT:                { icon: FileSearch,   colour: 'text-slate-500',   dot: 'bg-slate-700'   },
};

function eventConfig(type: string) {
  return EVENT_CONFIG[type] ?? EVENT_CONFIG.DEFAULT;
}

function ChainEvent({ event, index, total }: { event: AuditEvent; index: number; total: number }) {
  const [open, setOpen] = useState(false);
  const cfg = eventConfig(event.event_type);
  const Icon = cfg.icon;

  return (
    <div className="flex gap-3">
      {/* Timeline spine */}
      <div className="flex flex-col items-center flex-shrink-0">
        <div className={clsx('w-2.5 h-2.5 rounded-full mt-1 flex-shrink-0', cfg.dot)} />
        {index < total - 1 && <div className="w-px flex-1 bg-slate-800 mt-1" />}
      </div>

      {/* Content */}
      <div className="pb-4 flex-1 min-w-0">
        <button
          className="w-full text-left"
          onClick={() => setOpen(o => !o)}
        >
          <div className="flex items-start gap-2">
            <Icon className={clsx('w-3.5 h-3.5 mt-0.5 flex-shrink-0', cfg.colour)} />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span className="text-xs font-semibold text-slate-300">
                  {event.event_type.replace(/_/g, ' ')}
                </span>
                {event.domain && (
                  <span className="text-[10px] font-mono bg-slate-800 text-slate-500 px-1.5 py-0.5 rounded">
                    {event.domain}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2 mt-0.5">
                <span className="text-xs text-slate-600">{event.actor}</span>
                <span className="text-xs text-slate-700">·</span>
                <span className="text-xs text-slate-600" title={event.occurred_at}>
                  {formatDistanceToNow(new Date(event.occurred_at), { addSuffix: true })}
                </span>
                {event.event_hash && (
                  <span className="text-[9px] font-mono text-slate-700 ml-auto">
                    {event.event_hash.slice(0, 8)}
                  </span>
                )}
              </div>
            </div>
          </div>
        </button>

        {open && Object.keys(event.payload).length > 0 && (
          <div className="mt-2 ml-5 bg-slate-900/60 rounded-lg p-3">
            <pre className="text-[11px] text-slate-400 overflow-x-auto scrollbar-thin">
              {JSON.stringify(event.payload, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}

export function AuditPage() {
  const [correlationId, setCorrelationId] = useState('');
  const [submitted, setSubmitted] = useState('');
  const tenantId = localStorage.getItem('eaap_tenant') ?? 'tenant-default';

  const { data: events = [], isLoading, refetch } = useQuery({
    queryKey: ['audit-events', tenantId],
    queryFn: () => queryAuditEvents({ tenant_id: tenantId, limit: 50 }),
    refetchInterval: 30_000,
  });

  const chainQuery = useQuery({
    queryKey: ['audit-chain', submitted],
    queryFn: () => getAuditChain(submitted, tenantId),
    enabled: !!submitted,
  });

  const verifyMutation = useMutation({
    mutationFn: (cid: string) => verifyChain(cid),
  });

  return (
    <div className="p-6 max-w-6xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-white">Audit Trail</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          GR-008 — Immutable, cryptographically chained event records
        </p>
      </div>

      {/* Search + verify */}
      <div className="bg-[#151820] border border-slate-800 rounded-xl p-4">
        <p className="text-xs font-semibold text-slate-500 mb-3">Chain Lookup & Integrity Verification</p>
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-slate-600" />
            <input
              type="text"
              className="w-full bg-slate-900 border border-slate-700 rounded-lg pl-8 pr-3 py-2.5 text-sm font-mono text-slate-300 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
              placeholder="Correlation ID (UUID)"
              value={correlationId}
              onChange={e => setCorrelationId(e.target.value)}
            />
          </div>
          <button
            className="flex items-center gap-1.5 bg-blue-600 hover:bg-blue-500 text-white text-sm font-semibold px-4 py-2.5 rounded-lg transition-colors disabled:opacity-40"
            onClick={() => setSubmitted(correlationId)}
            disabled={!correlationId}
          >
            <Link2 className="w-3.5 h-3.5" /> Load Chain
          </button>
          <button
            className="flex items-center gap-1.5 bg-slate-700 hover:bg-slate-600 text-white text-sm font-semibold px-4 py-2.5 rounded-lg transition-colors disabled:opacity-40"
            onClick={() => verifyMutation.mutate(correlationId)}
            disabled={!correlationId || verifyMutation.isPending}
          >
            <ShieldCheck className="w-3.5 h-3.5" /> Verify
          </button>
        </div>

        {verifyMutation.data && (
          <div className={clsx(
            'mt-3 flex items-center gap-2 text-sm font-semibold px-3 py-2 rounded-lg',
            verifyMutation.data.integrity === 'intact'
              ? 'bg-emerald-500/10 text-emerald-400'
              : 'bg-red-500/10 text-red-400',
          )}>
            {verifyMutation.data.integrity === 'intact'
              ? <><CheckCircle2 className="w-4 h-4" /> Chain integrity intact — no tampering detected</>
              : <><XCircle className="w-4 h-4" /> Chain integrity VIOLATED — {verifyMutation.data.violations.length} violation(s)</>
            }
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-5">
        {/* Chain timeline */}
        {submitted && (
          <div className="bg-[#151820] border border-slate-800 rounded-xl overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-800">
              <p className="text-sm font-semibold text-slate-300">
                Audit Chain
                {chainQuery.data && (
                  <span className="ml-2 text-xs text-slate-500 font-normal">
                    {chainQuery.data.length} events
                  </span>
                )}
              </p>
              <p className="text-[11px] font-mono text-slate-600 mt-0.5 truncate">{submitted}</p>
            </div>
            <div className="p-5 max-h-[600px] overflow-y-auto scrollbar-thin">
              {chainQuery.isLoading ? (
                <p className="text-sm text-slate-500">Loading…</p>
              ) : chainQuery.data?.length === 0 ? (
                <p className="text-sm text-slate-500">No events found for this ID.</p>
              ) : (
                chainQuery.data?.map((ev: AuditEvent, i: number) => (
                  <ChainEvent key={ev.event_id} event={ev} index={i} total={chainQuery.data!.length} />
                ))
              )}
            </div>
          </div>
        )}

        {/* Recent events table */}
        <div className={clsx('bg-[#151820] border border-slate-800 rounded-xl overflow-hidden', !submitted && 'col-span-2')}>
          <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between">
            <p className="text-sm font-semibold text-slate-300">Recent Events</p>
            <button
              onClick={() => refetch()}
              className="text-slate-600 hover:text-slate-400 transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>

          {isLoading ? (
            <div className="p-5 text-sm text-slate-500">Loading…</div>
          ) : events.length === 0 ? (
            <div className="p-10 text-center">
              <FileSearch className="w-8 h-8 text-slate-700 mx-auto mb-2" />
              <p className="text-sm text-slate-500">No audit events yet</p>
              <p className="text-xs text-slate-600 mt-1">Submit a request to generate audit trail entries</p>
            </div>
          ) : (
            <div className="overflow-x-auto max-h-[600px] overflow-y-auto scrollbar-thin">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-[#151820]">
                  <tr className="border-b border-slate-800">
                    <th className="text-left px-4 py-3 text-slate-600 font-medium">Time</th>
                    <th className="text-left px-4 py-3 text-slate-600 font-medium">Event</th>
                    <th className="text-left px-4 py-3 text-slate-600 font-medium">Actor</th>
                    <th className="text-left px-4 py-3 text-slate-600 font-medium">Domain</th>
                    <th className="text-left px-4 py-3 text-slate-600 font-medium">Correlation</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((ev: AuditEvent) => {
                    const cfg = eventConfig(ev.event_type);
                    const Icon = cfg.icon;
                    return (
                      <tr
                        key={ev.event_id}
                        className="border-b border-slate-800/50 hover:bg-slate-800/20 cursor-pointer transition-colors"
                        onClick={() => { setCorrelationId(ev.correlation_id); setSubmitted(ev.correlation_id); }}
                      >
                        <td className="px-4 py-2.5 font-mono text-slate-600 whitespace-nowrap">
                          {format(new Date(ev.occurred_at), 'HH:mm:ss')}
                        </td>
                        <td className="px-4 py-2.5">
                          <div className="flex items-center gap-1.5">
                            <Icon className={clsx('w-3 h-3', cfg.colour)} />
                            <span className="text-slate-400">{ev.event_type.replace(/_/g, ' ')}</span>
                          </div>
                        </td>
                        <td className="px-4 py-2.5 text-slate-500 max-w-[120px] truncate">{ev.actor}</td>
                        <td className="px-4 py-2.5">
                          {ev.domain && (
                            <span className="font-mono text-slate-600 bg-slate-800 px-1.5 py-0.5 rounded text-[10px]">
                              {ev.domain}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-2.5 font-mono text-slate-700 max-w-[100px] truncate">
                          {ev.correlation_id.slice(0, 12)}…
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
