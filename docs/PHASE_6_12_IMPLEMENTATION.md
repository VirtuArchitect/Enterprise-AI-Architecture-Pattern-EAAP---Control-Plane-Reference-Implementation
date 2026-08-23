# Phase 6-12 Implementation Notes

## Phase 6: Public Demo Mode

The React UI now supports static demo mode through `VITE_EAAP_DEMO_MODE=true`
or automatic detection of `virtuarchitect.github.io`. Demo mode returns
deterministic sample health, request, approval, history, audit, and settings
responses from `ui/src/api/demoData.ts` and shows a static-demo banner. The
demo build writes to `ui/dist-demo`.

## Phase 7: Hosted API Demo

`ui/.env.github-pages.example` documents the switch from static demo mode to
hosted API mode. GitHub Pages remains static-only; live endpoints must run on a
separate container or platform service with CORS enabled for the Pages origin.

## Phase 8: Enterprise Identity

`config/identity/oidc-jwks.example.json` defines the OIDC/JWKS readiness
contract for issuer, client, required claims, role claims, and group-to-role
mappings. `scripts/validate_production_runtime.py` now validates this artifact.

## Phase 9: Connector Hardening

Production validation now requires connector contracts to keep mutation behind
dry-run, rollback, external change ID, and evidence gates. Vendor adapters
remain site-owned and disabled until those contracts are accepted.

## Phase 10: Evidence And Provenance

`config/evidence/provenance-policy.json` defines signature, field, status, and
freshness expectations for production evidence. The production validator checks
that signed evidence is the accepted production boundary.

## Phase 11: Kubernetes Validation

`scripts/validate_kubernetes_manifests.py` checks base/prod Kustomize files,
NetworkPolicy presence, production RBAC/signature/Vault markers, and TLS ingress
markers without adding a YAML runtime dependency.

## Phase 12: Release And Compliance Pack

`scripts/generate_release_evidence.py` creates a markdown release evidence
checklist under `docs/release/`. CI dry-runs this generator so release evidence
format drift is caught before tagging.
