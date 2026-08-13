import { FormEvent, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  ChevronDown,
  ClipboardCheck,
  FileText,
  Loader2,
  Send,
  ShieldCheck,
} from 'lucide-react';
import clsx from 'clsx';
import { submitRequest } from '../api/client';
import { ConfidenceBar, ConfidenceGauge } from '../components/ConfidenceBar';
import { GovernanceVerdictBadge } from '../components/GovernanceVerdictBadge';
import { GoverningRuleTable } from '../components/GoverningRuleTable';
import type { DomainType, OrchestrationRequest, OrchestrationResponse } from '../types/eaap';

const DOMAINS: DomainType[] = [
  'nutanix',
  'vmware',
  'netapp',
  'commvault',
  'windows',
  'rhel',
  'network',
  'security',
  'identity',
  'database',
  'kubernetes',
  'automation',
];

function getStored(key: string, fallback: string) {
  if (typeof window === 'undefined') return fallback;
  return localStorage.getItem(key) ?? fallback;
}

function ResultPanel({ response }: { response: OrchestrationResponse }) {
  const blockingRules = response.governance.rule_evaluations.filter(
    (item) => item.result === 'FAIL' && item.blocking,
  );
  const passCount = response.governance.rule_evaluations.filter((item) => item.result === 'PASS').length;

  return (
    <div className="space-y-5">
      <section className="panel overflow-hidden">
        <div className="border-b border-slate-200 px-5 py-4">
          <div className="flex items-start gap-4">
            <ConfidenceGauge confidence={response.aggregate_confidence} />
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <GovernanceVerdictBadge verdict={response.governance.verdict} size="lg" />
                <span className="rounded bg-slate-100 px-2 py-1 font-mono text-xs text-slate-600">
                  {response.correlation_id}
                </span>
                <Link
                  to={`/history?correlation_id=${encodeURIComponent(response.correlation_id)}`}
                  className="rounded border border-cyan-200 bg-cyan-50 px-2 py-1 text-xs font-semibold text-cyan-800 hover:bg-cyan-100"
                >
                  View in history
                </Link>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-slate-700">{response.governance.rationale}</p>
              <div className="mt-4 grid gap-3 md:grid-cols-4">
                <div className="rounded border border-slate-200 p-3">
                  <div className="label">Decision</div>
                  <div className="mt-1 truncate font-mono text-sm font-semibold text-slate-950">{response.decision}</div>
                </div>
                <div className="rounded border border-slate-200 p-3">
                  <div className="label">Approval</div>
                  <div className="mt-1 text-sm font-semibold text-slate-950">{response.required_approval_tier}</div>
                </div>
                <div className="rounded border border-slate-200 p-3">
                  <div className="label">Rules passed</div>
                  <div className="mt-1 text-sm font-semibold text-slate-950">
                    {passCount}/{response.governance.rule_evaluations.length}
                  </div>
                </div>
                <div className="rounded border border-slate-200 p-3">
                  <div className="label">Conflicts</div>
                  <div className="mt-1 text-sm font-semibold text-slate-950">{response.conflicts_detected.length}</div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {blockingRules.length > 0 && (
          <div className="border-b border-rose-100 bg-rose-50 px-5 py-3">
            <div className="flex gap-2 text-sm text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <div className="font-semibold">Execution is blocked until these controls are resolved.</div>
                <div className="mt-1 space-y-1">
                  {blockingRules.map((item) => (
                    <div key={item.rule}>
                      <span className="font-mono font-semibold">{item.rule}</span>: {item.rationale}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        <div className="grid gap-5 p-5 xl:grid-cols-[1fr_0.9fr]">
          <div>
            <p className="label">Authoritative recommendation</p>
            <div className="mt-2 whitespace-pre-wrap rounded border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
              {response.recommendation}
            </div>
          </div>
          <div>
            <p className="label">Domain assessments</p>
            <div className="mt-2 space-y-2">
              {response.domain_recommendations.map((rec) => (
                <div key={rec.recommendation_id} className="rounded border border-slate-200 p-3">
                  <div className="mb-2 flex items-center justify-between gap-3">
                    <span className="font-mono text-xs font-semibold uppercase text-slate-700">{rec.domain}</span>
                    <span className="text-xs text-slate-500">{rec.evidence.lowest_class} / {rec.blast_radius}</span>
                  </div>
                  <ConfidenceBar confidence={rec.confidence_score} />
                  <p className="mt-2 line-clamp-3 text-sm text-slate-600">{rec.recommendation}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-header">
          <p className="label">Governance evaluation</p>
          <h3 className="text-base font-semibold text-slate-950">Rule-by-rule control result</h3>
        </div>
        <div className="p-4">
          <GoverningRuleTable evaluations={response.governance.rule_evaluations} />
        </div>
      </section>

      {response.cab_integration_payload && (
        <section className="panel">
          <div className="panel-header">
            <p className="label">CAB integration</p>
            <h3 className="text-base font-semibold text-slate-950">Change advisory payload</h3>
          </div>
          <pre className="max-h-96 overflow-auto p-4 text-xs text-slate-700 scrollbar-thin">
            {JSON.stringify(response.cab_integration_payload, null, 2)}
          </pre>
        </section>
      )}
    </div>
  );
}

export function RequestPage() {
  const [intent, setIntent] = useState('');
  const [changeRequestId, setChangeRequestId] = useState('');
  const [environment, setEnvironment] = useState(() =>
    getStored('eaap_settings_defaultEnvironment', 'production'),
  );
  const [urgency, setUrgency] = useState<'Low' | 'Medium' | 'High'>(() =>
    getStored('eaap_settings_defaultUrgency', 'Medium') as 'Low' | 'Medium' | 'High',
  );
  const [maintenanceWindow, setMaintenanceWindow] = useState('');
  const [owner, setOwner] = useState('platform-operations-team');
  const [selectedDomains, setSelectedDomains] = useState<DomainType[]>([]);
  const [advancedOpen, setAdvancedOpen] = useState(true);

  const mutation = useMutation<OrchestrationResponse, Error, OrchestrationRequest>({
    mutationFn: (request) => submitRequest(request),
  });

  function toggleDomain(domain: DomainType) {
    setSelectedDomains((current) =>
      current.includes(domain) ? current.filter((item) => item !== domain) : [...current, domain],
    );
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    mutation.mutate({
      submitted_by: getStored('eaap_user', 'operator@enterprise.com'),
      tenant_id: getStored('eaap_tenant', 'tenant-default'),
      intent: intent.trim(),
      urgency,
      context: {
        environment,
        accountability_d2_owner: owner,
        ...(maintenanceWindow ? { maintenance_window: maintenanceWindow } : {}),
      },
      ...(selectedDomains.length ? { requested_domains: selectedDomains } : {}),
      ...(changeRequestId ? { change_request_id: changeRequestId } : {}),
    });
  }

  return (
    <div className="mx-auto grid max-w-7xl gap-5 xl:grid-cols-[420px_1fr]">
      <div className="space-y-5">
        <form onSubmit={handleSubmit} className="panel">
          <div className="panel-header">
            <p className="label">Intake</p>
            <h2 className="text-base font-semibold text-slate-950">Submit governed automation intent</h2>
          </div>
          <div className="space-y-4 p-4">
            <label className="block">
              <span className="label">Intent</span>
              <textarea
                className="textarea-field mt-2 min-h-36 resize-y"
                value={intent}
                onChange={(event) => setIntent(event.target.value)}
                placeholder="Assess impact and approval requirements for adding three Nutanix nodes to CLUSTER-HQ-01 during the Saturday maintenance window."
                required
              />
            </label>

            <div className="grid gap-3 md:grid-cols-2">
              <label className="block">
                <span className="label">Environment</span>
                <select className="field mt-2" value={environment} onChange={(event) => setEnvironment(event.target.value)}>
                  <option value="production">Production</option>
                  <option value="staging">Staging</option>
                  <option value="development">Development</option>
                  <option value="lab">Lab</option>
                </select>
              </label>
              <label className="block">
                <span className="label">Urgency</span>
                <select className="field mt-2" value={urgency} onChange={(event) => setUrgency(event.target.value as 'Low' | 'Medium' | 'High')}>
                  <option value="Low">Low</option>
                  <option value="Medium">Medium</option>
                  <option value="High">High</option>
                </select>
              </label>
            </div>

            <label className="block">
              <span className="label">Change request</span>
              <input
                className="field mt-2"
                value={changeRequestId}
                onChange={(event) => setChangeRequestId(event.target.value)}
                placeholder="CHG0012345"
              />
            </label>

            <button
              type="button"
              className="flex w-full items-center justify-between rounded border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              onClick={() => setAdvancedOpen((value) => !value)}
            >
              Advanced context
              <ChevronDown className={clsx('h-4 w-4 transition-transform', advancedOpen && 'rotate-180')} />
            </button>

            {advancedOpen && (
              <div className="space-y-4 rounded border border-slate-200 bg-slate-50 p-3">
                <label className="block">
                  <span className="label">D2 accountability owner</span>
                  <input className="field mt-2" value={owner} onChange={(event) => setOwner(event.target.value)} />
                </label>
                <label className="block">
                  <span className="label">Maintenance window</span>
                  <input
                    className="field mt-2"
                    value={maintenanceWindow}
                    onChange={(event) => setMaintenanceWindow(event.target.value)}
                    placeholder="Saturday 02:00-06:00 UTC"
                  />
                </label>
                <div>
                  <span className="label">Domain routing</span>
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {DOMAINS.map((domain) => (
                      <button
                        key={domain}
                        type="button"
                        onClick={() => toggleDomain(domain)}
                        className={clsx(
                          'rounded border px-2 py-1.5 text-left text-xs font-semibold capitalize',
                          selectedDomains.includes(domain)
                            ? 'border-cyan-500 bg-cyan-50 text-cyan-800'
                            : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50',
                        )}
                      >
                        {domain}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            )}

            <button className="primary-button w-full" disabled={mutation.isPending || !intent.trim()} type="submit">
              {mutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
              {mutation.isPending ? 'Evaluating request' : 'Run governance pipeline'}
            </button>
          </div>
        </form>

        <section className="panel p-4">
          <div className="flex gap-3">
            <ClipboardCheck className="mt-1 h-5 w-5 shrink-0 text-cyan-700" />
            <div>
              <h3 className="text-sm font-semibold text-slate-950">Submission checklist</h3>
              <ul className="mt-3 space-y-2 text-sm text-slate-600">
                <li className="flex gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-600" /> State the operational outcome, not only the tool action.</li>
                <li className="flex gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-600" /> Include environment, blast radius hints, and maintenance window.</li>
                <li className="flex gap-2"><CheckCircle2 className="mt-0.5 h-4 w-4 text-emerald-600" /> Add D2 accountability owner for GR-011 readiness.</li>
              </ul>
            </div>
          </div>
        </section>
      </div>

      <div className="space-y-5">
        {mutation.isPending && (
          <section className="panel p-5">
            <div className="flex items-center gap-3">
              <Loader2 className="h-5 w-5 animate-spin text-cyan-700" />
              <div>
                <h2 className="text-base font-semibold text-slate-950">Pipeline running</h2>
                <p className="text-sm text-slate-500">Classifying intent, collecting domain evidence, and evaluating all governing rules.</p>
              </div>
            </div>
            <div className="mt-5 grid gap-3 md:grid-cols-4">
              {['Classify', 'Delegate', 'Govern', 'Synthesize'].map((step) => (
                <div key={step} className="rounded border border-cyan-100 bg-cyan-50 p-3 text-sm font-semibold text-cyan-900">
                  {step}
                </div>
              ))}
            </div>
          </section>
        )}

        {mutation.isError && (
          <section className="panel border-rose-200 bg-rose-50 p-4 text-rose-800">
            <div className="flex gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <div>
                <h2 className="text-sm font-semibold">Request failed</h2>
                <p className="mt-1 text-sm">{mutation.error.message}</p>
              </div>
            </div>
          </section>
        )}

        {mutation.data ? (
          <ResultPanel response={mutation.data} />
        ) : !mutation.isPending && (
          <section className="panel grid min-h-[540px] place-items-center p-10 text-center">
            <div className="max-w-md">
              <ShieldCheck className="mx-auto h-12 w-12 text-slate-300" />
              <h2 className="mt-4 text-lg font-semibold text-slate-950">Governance result appears here</h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-500">
                Submit an orchestration request to receive the authoritative recommendation, confidence route,
                rule evaluation, and CAB payload.
              </p>
              <div className="mt-5 inline-flex items-center gap-2 rounded border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-600">
                <FileText className="h-4 w-4" />
                No draft execution token is issued until governance permits it.
              </div>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
