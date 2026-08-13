# RB-005: Backup And Restore

**Document ID:** EAAP-CP-RB-005
**Version:** 1.1
**Date:** 2026-08-12

## Purpose

Recover the local Docker Compose EAAP stack and define minimum production
backup responsibilities.

## Local Compose Backup

Run from the repository root:

```powershell
.\scripts\backup\backup-compose.ps1
```

Expected artifacts:

- PostgreSQL custom-format dump.
- Qdrant volume archive.
- NATS data archive.
- JSON backup manifest.

## Local Compose Restore

```powershell
.\scripts\backup\restore-compose.ps1 -ManifestPath .\backups\eaap-YYYYMMDD-HHMMSS-manifest.json
```

## Post-Restore Validation

```powershell
docker compose ps
python scripts\validate_production_runtime.py
python scripts\smoke_control_plane.py --timeout 120 --request-timeout 120
```

Also verify:

- Recent audit chains can be queried and verified.
- History search returns restored orchestration records.
- Approval queue state is expected.
- Policy pack and connector contract config are present.
- Enforcing-mode identity settings are restored for production-like
  environments.

## Production Requirements

- PostgreSQL: scheduled backups, PITR where available, quarterly restore test.
- Qdrant: snapshots or volume backup aligned to evidence ingestion windows.
- NATS: stream backup, replay, or accepted-loss design for event streams.
- Vault: platform-supported snapshot, unseal, and recovery procedures.
- Kubernetes: GitOps or equivalent record of manifests, image digests, secret
  references, ingress certificates, policy packs, and connector contracts.
- Audit integrity: no write traffic is reopened until sampled chain verification
  succeeds.

## Recovery Objectives

Initial targets until site SRE values are approved:

- RPO: 15 minutes for orchestration and audit data.
- RTO: 60 minutes for control-plane restoration.
- Audit integrity: sampled restored audit chains verify intact.

## Closure Checklist

- [ ] Restore completed without data-loss exception.
- [ ] Smoke test passed.
- [ ] Production readiness validation passed.
- [ ] Audit chain sampled and verified.
- [ ] Governance owner accepts reopening execution.
