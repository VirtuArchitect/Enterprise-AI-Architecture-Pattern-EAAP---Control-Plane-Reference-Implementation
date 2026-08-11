import React, { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Send, ChevronDown, ChevronUp, AlertCircle, CheckCircle2, Loader2 } from 'lucide-react';
import clsx from 'clsx';
import { submitRequest } from '../api/client';
import { GovernanceVerdictBadge } from '../components/GovernanceVerdictBadge';
import { ConfidenceBar, ConfidenceGauge } from '../components/ConfidenceBar';
import { GoverningRuleTable } from '../components/GoverningRuleTable';
import type { OrchestrationRequest, OrchestrationResponse } from '../types/eaap';

const PIPELINE_STEPS = [
  'Intent Classification',
  'Domain Delegation',
  'Evidence Aggregation',
  'Conflict Detection',
  'Confidence Assessment',
  'Governance Evaluation',
  'Output',
];

function PipelineAnimation({ active }: { active: boolean }) {
  const [step, setStep] = useState(0);

  React.useEffect(() => {
    if (!active) { setStep(0); return; }
    const id = setInterval(() => setStep(s => Math.min(s + 1, PIPELINE_STEPS.length - 1)), 600);
    return () => clearInterval(id);
  }, [active]);

  return (
    <div className="bg-[#151820] border border-slate-800 rounded-xl p-5">
      <div className="flex items-center gap-2 mb-4">
        <Loader2 className="w-4 h-4 text-blue-400 animate-spin" />
        <span className="text-sm font-medium text-slate-300">Running EAAP-ARCH-003 pipeline…</span>
      </div>
      <div className="flex items-center gap-0">
        {PIPELINE_STEPS.map((s, i) => (
          <React.Fragment key={s}>
            <div className="flex flex-col items-center gap-1.5">
              <div className={clsx(
                'w-2.5 h-2.5 rounded-full transition-all duration-300 relative',
                i < step  ? 'bg-emerald-500' :
                i === step ? 'bg-blue-400 pipeline-step-active' :
                'bg-slate-700',
              )} />
              <span className={clsx(
                'text-[9px] text-center max-w-[52px] leading-tight',
                i <= step ? 'text-slate-400' : 'text-slate-700',
              )}>{s}</span>
            </div>
            {i < PIPELINE_STEPS.length - 1 && (
              <div className={clsx(
                'flex-1 h-px mb-4 transition-colors duration-300',
                i < step ? 'bg-emerald-500/40' : 'bg-slate-800',
              )} />
            )}
          </React.Fragment>
        ))}
      </div>
    </div>
  );
}

function DomainCard({ rec }: { rec: any }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="border border-slate-800 rounded-lg overflow-hidden">
      <button
        className="w-full flex items-center gap-3 px-4 py-3 hover:bg-slate-800/30 transition-colors text-left"
        onClick={() => setOpen(o => !o)}
      >
        <span className="font-mono text-xs font-bold text-blue-400 uppercase tracking-wider w-20 flex-shrink-0">
          {rec.domain}
        </span>
        <div className="flex-1 min-w-0">
          <ConfidenceBar confidence={rec.confidence_score} height="xs" />
        </div>
        <span className="text-xs text-slate-600 ml-2 flex-shrink-0">
          {rec.evidence.lowest_class} · {rec.blast_radius}
        </span>
        {open ? <ChevronUp className="w-3.5 h-3.5 text-slate-500" /> : <ChevronDown className="w-3.5 h-3.5 text-slate-500" />}
      </button>
      {open && (
        <div className="px-4 pb-4 pt-1 border-t border-slate-800 space-y-3">
          <p className="text-sm text-slate-300 leading-relaxed whitespace-pre-wrap">
            {rec.recommendation}
          </p>
          {rec.rollback_steps.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-slate-500 mb-2">Rollback Steps</p>
              <ol className="space-y-1">
                {rec.rollback_steps.map((s: string, i: number) => (
                  <li key={i} className="text-xs text-slate-400 flex gap-2">
                    <span className="text-slate-600">{i + 1}.</span> {s}
                  </li>
                ))}
              </ol>
            </div>
          )}
          {rec.contraindications.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-amber-500/70 mb-2">Contraindications</p>
              <ul className="space-y-1">
                {rec.contraindications.map((c: string, i: number) => (
                  <li key={i} className="text-xs text-amber-400/70 flex gap-2">
                    <span>⚠</span> {c}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ResultPanel({ response }: { response: OrchestrationResponse }) {
  const [showRules, setShowRules] = useState(false);
  const [showDomains, setShowDomains] = useState(false);

  const blockingRules = response.governance.rule_evaluations.filter(e => e.result === 'FAIL' && e.blocking);
  const warnings = response.governance.rule_evaluations.filter(e => e.result === 'WARNING');

  return (
    <div className="space-y-4 animate-slide-in">

      {/* Verdict card */}
      <div className={clsx(
        'rounded-xl border p-5',
        response.governance.verdict === 'PROCEED'  ? 'bg-emerald-500/5 border-emerald-500/20' :
        response.governance.verdict === 'ESCALATE' ? 'bg-amber-500/5  border-amber-500/20'  :
        'bg-red-500/5 border-red-500/20',
      )}>
        <div className="flex items-start gap-4">
          <ConfidenceGauge confidence={response.aggregate_confidence} />
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-2 flex-wrap">
              <GovernanceVerdictBadge verdict={response.governance.verdict} size="lg" />
              <span className="text-xs text-slate-500 font-mono">{response.correlation_id.slice(0, 16)}…</span>
            </div>
            <p className="text-sm text-slate-400 leading-relaxed">{response.governance.rationale}</p>
            <div className="flex items-center gap-4 mt-3">
              <div>
                <p className="text-[10px] text-slate-600 mb-0.5">Approval Required</p>
                <p className="text-sm font-semibold text-white">{
                  { T0: 'None (Automated)', T1: 'Single Approver', T2: 'Dual Approver', T3: 'CAB / Leadership' }
                  [response.required_approval_tier] ?? response.required_approval_tier
                }</p>
              </div>
              <div>
                <p className="text-[10px] text-slate-600 mb-0.5">Decision</p>
                <p className="text-sm font-mono text-slate-300">{response.decision}</p>
              </div>
              <div>
                <p className="text-[10px] text-slate-600 mb-0.5">Conflicts</p>
                <p className="text-sm text-slate-300">
                  {response.conflicts_detected.length === 0
                    ? <span className="text-emerald-400">None</span>
                    : <span className="text-amber-400">{response.conflicts_detected.length} resolved</span>
                  }
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Blocking rule callout */}
      {blockingRules.length > 0 && (
        <div className="bg-red-500/5 border border-red-500/20 rounded-xl p-4">
          <div className="flex items-start gap-2">
            <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-red-400 mb-1">Execution Blocked</p>
              {blockingRules.map(r => (
                <p key={r.rule} className="text-sm text-red-300/70">
                  <span className="font-mono">{r.rule}</span>: {r.rationale}
                </p>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Recommendation */}
      <div className="bg-[#151820] border border-slate-800 rounded-xl p-5">
        <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">
          Authoritative Recommendation
        </p>
        <p className="text-sm text-slate-300 leading-relaxed whitespace-pre-wrap">
          {response.recommendation}
        </p>
      </div>

      {/* Governing rules */}
      <div className="bg-[#151820] border border-slate-800 rounded-xl overflow-hidden">
        <button
          className="w-full flex items-center justify-between px-5 py-4 hover:bg-slate-800/30 transition-colors"
          onClick={() => setShowRules(o => !o)}
        >
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-slate-300">Governing Rules</span>
            <span className="text-xs bg-slate-800 text-slate-400 px-2 py-0.5 rounded-full">
              {response.governance.rule_evaluations.filter(e => e.result === 'PASS').length}/
              {response.governance.rule_evaluations.length} passed
            </span>
            {blockingRules.length > 0 && (
              <span className="text-xs bg-red-500/10 text-red-400 px-2 py-0.5 rounded-full">
                {blockingRules.length} blocking
              </span>
            )}
          </div>
          {showRules ? <ChevronUp className="w-4 h-4 text-slate-500" /> : <ChevronDown className="w-4 h-4 text-slate-500" />}
        </button>
        {showRules && (
          <div className="px-3 pb-3 border-t border-slate-800">
            <GoverningRuleTable evaluations={response.governance.rule_evaluations} />
          </div>
        )}
      </div>

      {/* Domain recommendations */}
      {response.domain_recommendations.length > 0 && (
        <div className="bg-[#151820] border border-slate-800 rounded-xl overflow-hidden">
          <button
            className="w-full flex items-center justify-between px-5 py-4 hover:bg-slate-800/30 transition-colors"
            onClick={() => setShowDomains(o => !o)}
          >
            <span className="text-sm font-semibold text-slate-300">
              Domain Assessments ({response.domain_recommendations.length})
            </span>
            {showDomains ? <ChevronUp className="w-4 h-4 text-slate-500" /> : <ChevronDown className="w-4 h-4 text-slate-500" />}
          </button>
          {showDomains && (
            <div className="px-3 pb-3 space-y-1 border-t border-slate-800">
              {response.domain_recommendations.map(rec => (
                <DomainCard key={rec.recommendation_id} rec={rec} />
              ))}
            </div>
          )}
        </div>
      )}

      {/* CAB payload */}
      {response.cab_integration_payload && (
        <div className="bg-[#151820] border border-slate-800 rounded-xl p-5">
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">
            CAB Integration Payload
          </p>
          <pre className="text-xs text-slate-400 overflow-x-auto scrollbar-thin">
            {JSON.stringify(response.cab_integration_payload, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

export function RequestPage() {
  const [intent, setIntent] = useState('');
  const [crId, setCrId]     = useState('');
  const [env, setEnv]       = useState('production');
  const [mw, setMw]         = useState('');
  const [d2, setD2]         = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);

  const mutation = useMutation<OrchestrationResponse, Error, OrchestrationRequest>({
    mutationFn: (request) => submitRequest(request),
  });

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    mutation.mutate({
      submitted_by: localStorage.getItem('eaap_user') ?? 'operator@enterprise.com',
      tenant_id: localStorage.getItem('eaap_tenant') ?? 'tenant-default',
      intent,
      context: {
        environment: env,
        ...(mw && { maintenance_window: mw }),
        ...(d2 && { accountability_d2_owner: d2 }),
      },
      ...(crId && { change_request_id: crId }),
    });
  }

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-5">
      <div>
        <h1 className="text-xl font-semibold text-white">New Orchestration Request</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Describe your intent — the pipeline will classify, delegate, and govern automatically.
        </p>
      </div>

      {/* Form */}
      <form onSubmit={handleSubmit} className="bg-[#151820] border border-slate-800 rounded-xl p-5 space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-400 mb-2">Intent *</label>
          <textarea
            className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500 resize-none"
            rows={4}
            placeholder="e.g. Assess impact of expanding Nutanix cluster storage by adding 3 new nodes to cluster CLUSTER-HQ-01"
            value={intent}
            onChange={e => setIntent(e.target.value)}
            required
          />
        </div>

        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-2">Environment</label>
            <select
              className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 focus:outline-none focus:ring-1 focus:ring-blue-500"
              value={env} onChange={e => setEnv(e.target.value)}
            >
              <option value="production">Production</option>
              <option value="staging">Staging</option>
              <option value="development">Development</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-2">Change Request ID</label>
            <input
              type="text"
              className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
              placeholder="CHG0012345"
              value={crId} onChange={e => setCrId(e.target.value)}
            />
          </div>
        </div>

        {/* Advanced */}
        <button
          type="button"
          className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 transition-colors"
          onClick={() => setShowAdvanced(a => !a)}
        >
          {showAdvanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          Advanced context
        </button>

        {showAdvanced && (
          <div className="grid grid-cols-2 gap-4 pt-1">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-2">
                Maintenance Window
              </label>
              <input
                type="text"
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
                placeholder="Saturday 02:00–06:00 UTC"
                value={mw} onChange={e => setMw(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-2">
                D2 Accountability Owner <span className="text-slate-600">(GR-011)</span>
              </label>
              <input
                type="text"
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2.5 text-sm text-slate-200 placeholder-slate-600 focus:outline-none focus:ring-1 focus:ring-blue-500"
                placeholder="platform-operations-team"
                value={d2} onChange={e => setD2(e.target.value)}
              />
            </div>
          </div>
        )}

        <button
          type="submit"
          disabled={mutation.isPending || !intent.trim()}
          className="w-full flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-40 disabled:cursor-not-allowed text-white text-sm font-semibold py-2.5 rounded-lg transition-colors"
        >
          {mutation.isPending ? (
            <><Loader2 className="w-4 h-4 animate-spin" /> Running pipeline…</>
          ) : (
            <><Send className="w-4 h-4" /> Submit to EAAP Pipeline</>
          )}
        </button>
      </form>

      {/* Pipeline animation */}
      {mutation.isPending && <PipelineAnimation active />}

      {/* Error */}
      {mutation.isError && (
        <div className="flex items-start gap-3 bg-red-500/5 border border-red-500/20 rounded-xl p-4">
          <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
          <div>
            <p className="text-sm font-semibold text-red-400">Request failed</p>
            <p className="text-sm text-red-300/70 mt-0.5">{mutation.error.message}</p>
          </div>
        </div>
      )}

      {/* Result */}
      {mutation.data && <ResultPanel response={mutation.data} />}
    </div>
  );
}
