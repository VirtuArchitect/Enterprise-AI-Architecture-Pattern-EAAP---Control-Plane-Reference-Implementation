import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { format, formatDistanceToNow } from 'date-fns';
import {
  AlertTriangle,
  CheckCircle2,
  FileSearch,
  Link2,
  Play,
  RefreshCw,
  Search,
  ShieldCheck,
  ShieldOff,
  XCircle,
} from 'lucide-react';
import clsx from 'clsx';
import { getAuditChain, queryAuditEvents, verifyChain } from '../api/client';
import type { AuditEvent } from '../types/eaap';

const EVENT_CONFIG: Record<string, { icon: typeof FileSearch; cls: string }> = {
  REQUEST_RECEIVED: { icon: FileSearch, cls: 'text-slate-600 bg-slate-100 border-slate-200' },
  GOVERNANCE_EVALUATED: { icon: ShieldCheck, cls: 'text-cyan-800 bg-cyan-50 border-cyan-200' },
  GOVERNING_RULE_FAILED: { icon: ShieldOff, cls: 'text-rose-700 bg-rose-50 border-rose-200' },
  EXECUTION_STARTED: { icon: Play, cls: 'text-amber-800 bg-amber-50 border-amber-200' },
  EXECUTION_COMPLETED: { icon: CheckCircle2, cls: 'text-emerald-700 bg-emerald-50 border-emerald-200' },
  EXECUTION_FAILED: { icon: XCircle, cls: 'text-rose-700 bg-rose-50 border-rose-200' },
  APPROVAL_REQUESTED: { icon: AlertTriangle, cls: 'text-amber-800 bg-amber-50 border-amber-200' },
  APPROVAL_GRANTED: { icon: CheckCircle2, cls: 'text-emerald-700 bg-emerald-50 border-emerald-200' },
  APPROVAL_REJECTED: { icon: XCircle, cls: 'text-rose-700 bg-rose-50 border-rose-200' },
};

function getStored(key: string, fallback: string) {
  if (typeof window === 'undefined') return fallback;
  return localStorage.getItem(key) ?? fallback;
}

function eventConfig(type: string) {
  return EVENT_CONFIG[type] ?? EVENT_CONFIG.REQUEST_RECEIVED;
}

function EventPill({ type }: { type: string }) {
  const cfg = eventConfig(type);
  const Icon = cfg.icon;
  return (
    <span className={clsx('inline-flex items-center gap-1 rounded border px-2 py-0.5 text-xs font-semibold', cfg.cls)}>
      <Icon className="h-3 w-3" />
      {type.replace(/_/g, ' ')}
    </span>
  );
}

function ChainTimeline({ events }: { events: AuditEvent[] }) {
  return (
    <div className="space-y-0">
      {events.map((event, index) => (
        <div key={event.event_id} className="grid grid-cols-[18px_1fr] gap-3">
          <div className="flex flex-col items-center">
            <span className="mt-2 h-2.5 w-2.5 rounded-full bg-cyan-600" />
            {index < events.length - 1 && <span className="mt-1 w-px flex-1 bg-slate-200" />}
          </div>
          <div className="pb-4">
            <div className="rounded border border-slate-200 bg-white p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <EventPill type={event.event_type} />
                <span className="text-xs text-slate-500">
                  {formatDistanceToNow(new Date(event.occurred_at), { addSuffix: true })}
                </span>
              </div>
              <div className="mt-2 grid gap-2 text-xs text-slate-600 md:grid-cols-3">
                <div>
                  <span className="font-semibold text-slate-500">Actor:</span> {event.actor}
                </div>
                <div>
                  <span className="font-semibold text-slate-500">Domain:</span> {event.domain ?? 'n/a'}
                </div>
                <div className="truncate font-mono">
                  <span className="font-sans font-semibold text-slate-500">Hash:</span> {event.event_hash?.slice(0, 12) ?? 'pending'}
                </div>
              </div>
              {Object.keys(event.payload ?? {}).length > 0 && (
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs font-semibold text-slate-600">Payload</summary>
                  <pre className="mt-2 max-h-64 overflow-auto rounded bg-slate-950 p-3 text-xs text-slate-100 scrollbar-thin">
                    {JSON.stringify(event.payload, null, 2)}
                  </pre>
                </details>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

export function AuditPage() {
  const tenantId = getStored('eaap_tenant', 'tenant-default');
  const [correlationId, setCorrelationId] = useState('');
  const [activeCorrelationId, setActiveCorrelationId] = useState('');

  const { data: events = [], isLoading, refetch } = useQuery({
    queryKey: ['audit-events', tenantId],
    queryFn: () => queryAuditEvents({ tenant_id: tenantId, limit: 100 }),
    refetchInterval: 30_000,
  });

  const chainQuery = useQuery({
    queryKey: ['audit-chain', activeCorrelationId, tenantId],
    queryFn: () => getAuditChain(activeCorrelationId, tenantId),
    enabled: Boolean(activeCorrelationId),
  });

  const verifyMutation = useMutation({
    mutationFn: (id: string) => verifyChain(id),
  });

  function loadChain(id = correlationId) {
    if (!id.trim()) return;
    setCorrelationId(id);
    setActiveCorrelationId(id);
  }

  return (
    <div className="mx-auto grid max-w-7xl gap-5 xl:grid-cols-[1fr_440px]">
      <section className="panel overflow-hidden">
        <div className="panel-header flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="label">Recent events</p>
            <h2 className="text-base font-semibold text-slate-950">Tenant audit stream</h2>
          </div>
          <div className="flex items-center gap-2">
            <span className="rounded border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-semibold text-slate-600">
              {tenantId}
            </span>
            <button
              type="button"
              className="grid h-8 w-8 place-items-center rounded border border-slate-200 text-slate-500 hover:bg-slate-50"
              onClick={() => refetch()}
              title="Refresh"
              aria-label="Refresh audit events"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="border-b border-slate-200 bg-slate-50 p-3">
          <div className="flex gap-2">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                className="field pl-9 font-mono"
                value={correlationId}
                onChange={(event) => setCorrelationId(event.target.value)}
                placeholder="Correlation ID"
              />
            </div>
            <button className="primary-button" disabled={!correlationId.trim()} onClick={() => loadChain()}>
              <Link2 className="h-4 w-4" />
              Load chain
            </button>
            <button
              className="secondary-button"
              disabled={!correlationId.trim() || verifyMutation.isPending}
              onClick={() => verifyMutation.mutate(correlationId)}
            >
              <ShieldCheck className="h-4 w-4" />
              Verify
            </button>
          </div>

          {verifyMutation.data && (
            <div
              className={clsx(
                'mt-3 flex items-center gap-2 rounded border px-3 py-2 text-sm font-semibold',
                verifyMutation.data.integrity === 'intact'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                  : 'border-rose-200 bg-rose-50 text-rose-800',
              )}
            >
              {verifyMutation.data.integrity === 'intact' ? (
                <>
                  <CheckCircle2 className="h-4 w-4" />
                  Chain integrity intact
                </>
              ) : (
                <>
                  <XCircle className="h-4 w-4" />
                  Chain integrity violation detected
                </>
              )}
            </div>
          )}
        </div>

        {isLoading ? (
          <div className="p-8 text-sm text-slate-500">Loading audit events...</div>
        ) : events.length === 0 ? (
          <div className="grid min-h-96 place-items-center p-8 text-center">
            <div>
              <FileSearch className="mx-auto h-12 w-12 text-slate-300" />
              <h3 className="mt-3 text-base font-semibold text-slate-950">No audit events yet</h3>
              <p className="mt-1 text-sm text-slate-500">Submit a request to populate the tenant audit stream.</p>
            </div>
          </div>
        ) : (
          <div className="max-h-[660px] overflow-auto scrollbar-thin">
            <table className="enterprise-table">
              <thead className="sticky top-0 z-10">
                <tr>
                  <th>Time</th>
                  <th>Event</th>
                  <th>Actor</th>
                  <th>Domain</th>
                  <th>Correlation</th>
                </tr>
              </thead>
              <tbody>
                {events.map((event) => (
                  <tr key={event.event_id} className="cursor-pointer hover:bg-slate-50" onClick={() => loadChain(event.correlation_id)}>
                    <td className="whitespace-nowrap font-mono text-xs text-slate-600">
                      {format(new Date(event.occurred_at), 'yyyy-MM-dd HH:mm:ss')}
                    </td>
                    <td><EventPill type={event.event_type} /></td>
                    <td className="max-w-48 truncate">{event.actor}</td>
                    <td>{event.domain ?? <span className="text-slate-400">n/a</span>}</td>
                    <td className="max-w-52 truncate font-mono text-xs text-slate-500">{event.correlation_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <aside className="panel sticky top-20 max-h-[calc(100vh-6rem)] overflow-auto">
        <div className="panel-header">
          <p className="label">Chain detail</p>
          <h2 className="truncate text-base font-semibold text-slate-950">
            {activeCorrelationId || 'Select a correlation ID'}
          </h2>
        </div>
        <div className="p-4">
          {!activeCorrelationId ? (
            <div className="grid min-h-80 place-items-center text-center">
              <div>
                <Link2 className="mx-auto h-10 w-10 text-slate-300" />
                <h3 className="mt-3 text-base font-semibold text-slate-950">No chain loaded</h3>
                <p className="mt-1 text-sm text-slate-500">Pick an audit row or search by correlation ID.</p>
              </div>
            </div>
          ) : chainQuery.isLoading ? (
            <div className="text-sm text-slate-500">Loading chain...</div>
          ) : !chainQuery.data?.length ? (
            <div className="text-sm text-slate-500">No events found for this correlation ID.</div>
          ) : (
            <ChainTimeline events={chainQuery.data} />
          )}
        </div>
      </aside>
    </div>
  );
}
