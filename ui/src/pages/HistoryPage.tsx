import { useMemo, useState, type FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Clock3, FileSearch, Search, ShieldAlert } from 'lucide-react';
import clsx from 'clsx';

import { getOrchestrationResult, searchOrchestrationHistory } from '../api/client';
import { ConfidenceBar } from '../components/ConfidenceBar';
import { GovernanceVerdictBadge } from '../components/GovernanceVerdictBadge';
import { GoverningRuleTable } from '../components/GoverningRuleTable';
import type { OrchestrationHistoryItem } from '../types/eaap';

function stored(key: string, fallback: string) {
  if (typeof window === 'undefined') return fallback;
  return localStorage.getItem(key) ?? fallback;
}

function formatDate(value?: string) {
  if (!value) return 'Pending';
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}

function DecisionPill({ value }: { value?: string }) {
  const cls = value?.includes('BLOCK')
    ? 'border-rose-200 bg-rose-50 text-rose-700'
    : value?.includes('ESCALATE')
      ? 'border-amber-200 bg-amber-50 text-amber-800'
      : value
        ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
        : 'border-slate-200 bg-slate-50 text-slate-500';
  return <span className={clsx('rounded border px-2 py-0.5 text-xs font-semibold', cls)}>{value ?? 'Pending'}</span>;
}

function ConfidenceValue({ value }: { value?: number }) {
  if (typeof value !== 'number') {
    return <span className="text-sm text-slate-400">Pending</span>;
  }
  const pct = Math.round(value * 100);
  return (
    <div className="min-w-24">
      <div className="flex items-center justify-between gap-2 text-xs text-slate-500">
        <span>Confidence</span>
        <span className="font-mono font-semibold text-slate-800">{pct}%</span>
      </div>
      <div className="mt-1 h-1.5 rounded-full bg-slate-200">
        <div className="h-1.5 rounded-full bg-cyan-600" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function ResultDetail({ correlationId, tenantId }: { correlationId?: string; tenantId: string }) {
  const query = useQuery({
    queryKey: ['orchestration-result', correlationId, tenantId],
    queryFn: () => getOrchestrationResult(correlationId!, tenantId),
    enabled: Boolean(correlationId),
  });

  if (!correlationId) {
    return (
      <div className="panel grid min-h-[420px] place-items-center p-8 text-center">
        <div>
          <FileSearch className="mx-auto h-9 w-9 text-slate-300" />
          <h3 className="mt-4 text-base font-semibold text-slate-950">Select a history item</h3>
          <p className="mt-2 max-w-md text-sm text-slate-500">
            Choose a persisted orchestration result to inspect governance, domain evidence, and CAB payload details.
          </p>
        </div>
      </div>
    );
  }

  if (query.isLoading) {
    return <div className="panel p-6 text-sm text-slate-500">Loading orchestration result...</div>;
  }

  if (query.isError || !query.data) {
    return (
      <div className="panel border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
        Unable to load the selected orchestration result.
      </div>
    );
  }

  const result = query.data;
  return (
    <div className="space-y-4">
      <div className="panel p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="label">Authoritative recommendation</p>
            <h3 className="mt-1 text-base font-semibold text-slate-950">{result.decision}</h3>
          </div>
          <GovernanceVerdictBadge verdict={result.governance.verdict} />
        </div>
        <p className="mt-4 whitespace-pre-wrap text-sm leading-6 text-slate-700">{result.recommendation}</p>
        <div className="mt-4">
          <ConfidenceBar confidence={result.aggregate_confidence} />
        </div>
      </div>

      <div className="panel p-5">
        <p className="label">Domain assessments</p>
        <div className="mt-3 space-y-3">
          {result.domain_recommendations.map((rec) => (
            <div key={rec.recommendation_id} className="rounded border border-slate-200 p-3">
              <div className="flex items-center justify-between gap-3">
                <span className="font-mono text-xs font-semibold uppercase text-slate-700">{rec.domain}</span>
                <span className="text-xs text-slate-500">{Math.round(rec.confidence_score * 100)}% confidence</span>
              </div>
              <p className="mt-2 text-sm text-slate-600">{rec.rationale}</p>
              {Boolean(rec.metadata?.instruction_profile) && (
                <p className="mt-2 text-xs text-slate-400">
                  Instruction profile loaded for this recommendation.
                </p>
              )}
            </div>
          ))}
        </div>
      </div>

      <div className="panel p-5">
        <p className="label">Governing rules</p>
        <div className="mt-3">
          <GoverningRuleTable evaluations={result.governance.rule_evaluations} />
        </div>
      </div>
    </div>
  );
}

export function HistoryPage() {
  const [params, setParams] = useSearchParams();
  const tenantId = stored('eaap_tenant', 'tenant-default');
  const limit = Number(stored('eaap_settings_historyLimit', '50'));
  const q = params.get('q') ?? '';
  const selected = params.get('correlation_id') ?? undefined;
  const [draft, setDraft] = useState(q);

  const history = useQuery({
    queryKey: ['orchestration-history', tenantId, q, limit],
    queryFn: () => searchOrchestrationHistory({ tenant_id: tenantId, q: q || undefined, limit }),
  });

  const rows = history.data ?? [];
  const selectedRow = useMemo(
    () => rows.find((row) => row.correlation_id === selected),
    [rows, selected],
  );

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    const next = new URLSearchParams(params);
    if (draft.trim()) next.set('q', draft.trim());
    else next.delete('q');
    next.delete('correlation_id');
    setParams(next);
  }

  function selectRow(row: OrchestrationHistoryItem) {
    const next = new URLSearchParams(params);
    next.set('correlation_id', row.correlation_id);
    setParams(next);
  }

  return (
    <div className="mx-auto grid max-w-7xl gap-5 xl:grid-cols-[minmax(0,1fr)_520px]">
      <section className="space-y-4">
        <div className="panel p-4">
          <form onSubmit={submitSearch} className="flex flex-col gap-3 md:flex-row">
            <label className="relative min-w-0 flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                className="field pl-9"
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                placeholder="Search correlation ID, change request, user, intent, or verdict"
              />
            </label>
            <button type="submit" className="primary-button h-10 px-4">
              Search
            </button>
          </form>
          <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span>Tenant: {tenantId}</span>
            {q && <span className="rounded bg-slate-100 px-2 py-1">Query: {q}</span>}
          </div>
        </div>

        <div className="panel overflow-hidden">
          <div className="border-b border-slate-200 px-4 py-3">
            <p className="label">Persisted orchestration history</p>
          </div>
          {history.isLoading ? (
            <div className="p-6 text-sm text-slate-500">Loading history...</div>
          ) : history.isError ? (
            <div className="m-4 rounded border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
              <AlertCircle className="mr-2 inline h-4 w-4" />
              History is unavailable. Check the orchestrator database connection.
            </div>
          ) : rows.length === 0 ? (
            <div className="grid min-h-[300px] place-items-center p-8 text-center">
              <div>
                <Clock3 className="mx-auto h-8 w-8 text-slate-300" />
                <h3 className="mt-3 text-base font-semibold text-slate-950">No persisted requests found</h3>
                <p className="mt-2 text-sm text-slate-500">Submit a governed request, then return here to search it.</p>
              </div>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {rows.map((row) => (
                <button
                  key={row.correlation_id}
                  type="button"
                  onClick={() => selectRow(row)}
                  className={clsx(
                    'grid w-full gap-4 px-4 py-4 text-left transition hover:bg-slate-50 lg:grid-cols-[150px_minmax(0,1fr)_180px]',
                    selected === row.correlation_id && 'bg-cyan-50 hover:bg-cyan-50',
                  )}
                >
                  <div>
                    <div className="text-sm font-semibold text-slate-950">{formatDate(row.submitted_at)}</div>
                    <div className="mt-1 font-mono text-xs text-slate-500">{row.correlation_id.slice(0, 8)}</div>
                    <div className="mt-1 text-xs text-slate-500">{row.submitted_by}</div>
                  </div>

                  <div className="min-w-0">
                    <div className="line-clamp-2 text-sm font-semibold leading-5 text-slate-950">{row.intent}</div>
                    <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                      <span className="rounded border border-slate-200 bg-white px-2 py-0.5 font-mono text-slate-600">
                        {row.change_request_id ?? 'No change request'}
                      </span>
                      {row.governance_verdict && (
                        <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 font-semibold text-slate-600">
                          {row.governance_verdict}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex items-start justify-between gap-4 lg:flex-col lg:items-stretch">
                    <DecisionPill value={row.decision} />
                    <ConfidenceValue value={row.aggregate_confidence} />
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </section>

      <aside>
        {selectedRow && (
          <div className="mb-4 panel p-4">
            <div className="flex items-start gap-3">
              {selectedRow.governance_verdict === 'BLOCK' ? (
                <ShieldAlert className="h-5 w-5 text-rose-500" />
              ) : (
                <CheckCircle2 className="h-5 w-5 text-emerald-500" />
              )}
              <div>
                <p className="label">Selected result</p>
                <p className="mt-1 break-all font-mono text-xs text-slate-500">{selectedRow.correlation_id}</p>
              </div>
            </div>
          </div>
        )}
        <ResultDetail correlationId={selected} tenantId={tenantId} />
      </aside>
    </div>
  );
}
