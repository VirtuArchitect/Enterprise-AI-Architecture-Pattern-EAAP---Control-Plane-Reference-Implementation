# EAAP Release Readiness

## Required Evidence

- `python -m ruff check shared governance orchestrator execution-gateway agents audit approval-workflow policy-engine scripts`
- `python -m pytest -q`
- `npm run build` from `ui`
- `docker compose config --quiet`
- `python scripts/validate_postgres_migrations.py`
- `python scripts/validate_kubernetes_manifests.py`
- `python scripts/smoke_control_plane.py --timeout 120 --request-timeout 120`
- `python scripts/validate_production_runtime.py`
- `python scripts/generate_release_evidence.py --version <version>`

## Production Gates

- Replace all example secrets, including `JWT_SECRET_KEY`, `EAAP_SERVICE_TOKEN`,
  database credentials, and Vault credentials.
- Set `EAAP_ENV=production` and `EAAP_RBAC_MODE=enforcing`.
- Configure enterprise identity through JWT or trusted proxy headers.
- Replace `config/identity/oidc-jwks.example.json` with the enterprise-approved
  OIDC/JWKS issuer, client, claims, and role mappings before production use.
- Validate connector contracts and only enable live vendor adapters with
  approved service credentials.
- Confirm evidence provenance policy and signing keys are enforced for
  production evidence ingestion.
- Confirm backup/restore runbooks and SLO alert response runbooks have been
  exercised in the target environment.
- Confirm PostgreSQL migrations have been applied or the target database is
  already at the expected `schema_migrations` version.
- Produce an SBOM and container vulnerability scan before tagging a release.

## Release Boundary

This repository is a production-oriented reference implementation. A release is
ready for enterprise pilot only after the required evidence above passes in the
target environment and the site owner accepts residual identity, connector, and
operations risks.
