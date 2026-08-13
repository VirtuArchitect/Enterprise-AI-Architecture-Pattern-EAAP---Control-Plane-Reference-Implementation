import { AlertTriangle, CheckCircle2, FileCheck2, GitBranch, KeyRound, ShieldCheck } from 'lucide-react';

const sections = [
  {
    title: 'Identity',
    icon: KeyRound,
    items: [
      'Production-like environments default to enforcing RBAC',
      'Tenant, subject, and role are required in enforcing mode',
      'Service-to-service calls can use the shared service-token boundary',
    ],
  },
  {
    title: 'Connector Governance',
    icon: GitBranch,
    items: [
      'Connector contracts declare read-only and mutating actions',
      'Mutation requires approval, token scope, and rollback reference',
      'Vendor adapters remain disabled until site-owned credentials are configured',
    ],
  },
  {
    title: 'Policy Packs',
    icon: ShieldCheck,
    items: [
      'Balanced, strict, and autopilot packs are versioned',
      'Strict mode blocks production mutation without change request reference',
      'Policy responses include pack and version metadata',
    ],
  },
  {
    title: 'Release Evidence',
    icon: FileCheck2,
    items: [
      'Docker smoke proves governed execution and audit-chain integrity',
      'Production validation checks Kubernetes, connector, and policy artifacts',
      'Threat model and release checklist are tracked as repository artifacts',
    ],
  },
];

export function ReadinessPage() {
  return (
    <div className="space-y-5">
      <div className="grid gap-4 lg:grid-cols-4">
        {sections.map(({ title, icon: Icon, items }) => (
          <section key={title} className="rounded border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex items-center gap-2">
              <Icon className="h-5 w-5 text-cyan-700" />
              <h2 className="text-sm font-semibold text-slate-950">{title}</h2>
            </div>
            <ul className="mt-4 space-y-3 text-sm text-slate-600">
              {items.map((item) => (
                <li key={item} className="flex gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>

      <section className="rounded border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
        <div className="flex items-center gap-2 font-semibold">
          <AlertTriangle className="h-5 w-5" />
          Remaining Production Gate
        </div>
        <p className="mt-2 max-w-4xl">
          Before live infrastructure mutation, configure enterprise OIDC/JWKS, rotate all example
          secrets, run the production validation script, and replace connector stubs with
          site-owned vendor adapters that produce external change IDs and rollback evidence.
        </p>
      </section>
    </div>
  );
}
