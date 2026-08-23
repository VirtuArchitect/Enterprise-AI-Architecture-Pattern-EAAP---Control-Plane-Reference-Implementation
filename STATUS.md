# EAAP Control Plane Status

This file records the current maturity boundary for the EAAP Control Plane
reference implementation. It is intended to keep public claims aligned with
implementation evidence.

## Summary

| Area | Status | Evidence / boundary |
| --- | --- | --- |
| EAAP architecture | Published architecture pattern | External paper/reference set, HLD, ADRs |
| Governance evaluator | Implemented | GR-001 to GR-011 evaluator with unit tests |
| Execution token validation | Implemented | Gateway token validator unit tests; actor, tenant, action, resource, expiry, approval, rollback-reference checks, and Docker smoke token persistence |
| Orchestration pipeline | Implemented, Phase 1 | Keyword/domain routing and inline governance evaluation |
| Domain-agent framework | Implemented, reference agents | Multiple reference agents; live platform integrations are not production validated |
| Nutanix workflow example | Implemented example | Local example workflow, not a live infrastructure execution proof |
| Approval workflow | Implemented local control path | Persistent approval queue, approver decisions, and approved-token issuance are implemented; enterprise approval integrations are not complete |
| Audit service | Implemented local control path | Audit API, tamper-evident utilities, gateway execution tests, and Docker smoke chain verification are implemented; enterprise retention/export validation remains open |
| Policy engine | Scaffolded / partial | Policy service exists; organisational policy catalogue is not mature |
| Evidence engine | Scaffolded / partial | Ingestion/retrieval components and provenance policy exist; RAG confidence calibration remains open |
| UI | Static demo + prototype | React/Vite operator UI exists with GitHub Pages static demo mode; live API mode requires hosted services |
| Docker Compose | Implemented local stack | Local/development deployment path |
| PostgreSQL schema versioning | Implemented baseline | `schema_migrations` baseline, migration validator, and optional apply script exist; full Alembic-style downgrade/branch management is not implemented |
| Kubernetes manifests | Scaffolded + static validation | Manifests exist and static validator checks readiness markers; real cluster validation not established |
| Vault integration | Scaffolded / dev-mode | Dev/local configuration present; production secret lifecycle not validated |
| mTLS / service mesh | Planned | Ingress/TLS markers exist; service-mesh mTLS is not yet implemented |
| ITSM integration | Partial / planned | Helper scaffolding exists; full ServiceNow/Jira integration is not complete |
| Temporal workflows | Experimental / planned | Workflow scaffold exists; not part of the verified Phase 1 path |
| Empirical enterprise validation | Not established | No production enterprise validation claim |
| Formal standard | No | Architecture/research work only |
| Certification framework | No | No certification claim |

## Verified Checks

The current baseline is expected to pass:

```bash
python -m pytest -q
python -m ruff check shared governance orchestrator execution-gateway agents audit approval-workflow policy-engine evidence-engine sdk
python -m bandit -r shared governance orchestrator execution-gateway agents audit approval-workflow policy-engine evidence-engine sdk -ll
npm --prefix ui run type-check
npm --prefix ui run build
docker compose config --quiet
python scripts/validate_postgres_migrations.py
python scripts/validate_kubernetes_manifests.py
python scripts/validate_production_runtime.py
python scripts/smoke_control_plane.py --timeout 120 --request-timeout 120
```

Docker Compose smoke status:

- 2026-08-13: `python scripts/smoke_control_plane.py --timeout 120
  --request-timeout 120` passed against the local Docker Compose stack after
  rebuilding orchestrator and gateway images. Evidence covered service health,
  approval quorum, post-approval token issuance with persisted tenant and actor
  scope, gateway execution by server-side `token_id`, required audit events,
  audit-chain integrity, and fail-closed token issuance before approval quorum.

## Claims To Avoid

Do not describe this repository as:

- production-ready
- production-grade
- certified
- formally proven
- peer reviewed
- an industry standard
- an autonomous infrastructure operator

Preferred wording:

- active reference implementation
- production-oriented reference implementation
- EAAP control-plane reference implementation
- governance-oriented architecture for controlled agentic AI systems

## Next Alignment Work

- Add broader integration tests for API/router orchestration, approval, audit, and gateway flows.
- Keep Docker Compose smoke evidence current for each release candidate.
- Validate Kubernetes manifests in a real cluster after static validation passes.
- Extend PostgreSQL migration workflow with downgrade and branching policy if
  schema evolution becomes multi-team or release-train driven.
- Wire signed evidence policy into the retrieval UI and production ingestion flows.
- Add service-mesh mTLS deployment controls.
- Add UI screenshots and accessibility checks.
