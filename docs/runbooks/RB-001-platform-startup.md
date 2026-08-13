# RB-001: EAAP Control Plane Platform Startup

**Document ID:** EAAP-CP-RB-001
**Version:** 1.1
**Date:** 2026-08-12

## Purpose

Start and validate the local EAAP Docker control plane and confirm the production
readiness artifacts before any production-like deployment.

## Prerequisites

- Docker and Docker Compose installed.
- `.env` created from `.env.example`.
- Local ports available: `8000`, `8001`, `8002`, `8003`, `8004`, `8005`,
  `8006`, `8010`, `5432`, `4222`, `6333`, `8200`, and `9090`.
- Secrets changed from examples: `POSTGRES_PASSWORD`, `VAULT_DEV_TOKEN`,
  `JWT_SECRET_KEY`, and `EAAP_SERVICE_TOKEN`.

## Local Startup

```powershell
Copy-Item .env.example .env
docker compose up -d
docker compose ps
```

For local development the default is `EAAP_ENV=development` and
`EAAP_RBAC_MODE=advisory`. For production-like validation set
`EAAP_ENV=production`, `EAAP_RBAC_MODE=enforcing`, and configure either bearer
JWT identity, trusted proxy identity headers, or service-token authentication.

## Service Health Endpoints

| Service | URL |
|---------|-----|
| Orchestrator | http://localhost:8000/health |
| Governance | http://localhost:8001/health |
| Execution Gateway | http://localhost:8002/health |
| Audit | http://localhost:8003/health |
| Approval Workflow | http://localhost:8004/health |
| Policy Engine | http://localhost:8005/health |
| Evidence Engine | http://localhost:8006/health |
| Agents | http://localhost:8010/health |
| Prometheus | http://localhost:9090/-/healthy |
| Vault | http://localhost:8200/v1/sys/health |
| NATS | http://localhost:8222/healthz |

## Validation

Run the full local control-plane smoke:

```powershell
python scripts\smoke_control_plane.py --timeout 120 --request-timeout 120
```

Run the production artifact validator:

```powershell
python scripts\validate_production_runtime.py
```

Expected smoke proof:

- health checks pass for orchestrator, governance, gateway, audit, approval,
  and agents.
- approval quorum can be completed.
- post-approval token issuance succeeds.
- gateway executes by server-side `token_id`.
- audit chain contains governed execution events and verifies intact.
- token issuance is blocked before required approval quorum.

## Production Configuration Checks

- `EAAP_ENV=production`
- `EAAP_RBAC_MODE=enforcing`
- `AUTH_TRUSTED_PROXY_HEADERS=true` only behind a trusted identity proxy.
- `EAAP_SERVICE_TOKEN` rotated and stored in the platform secret manager.
- `EAAP_POLICY_PACK=strict` or a site-approved `EAAP_POLICY_PACK_FILE`.
- `EAAP_CONNECTOR_CONTRACT_FILE=config/connectors/enterprise-connectors.json`
  or a site-owned connector contract file.
- `EVIDENCE_REQUIRE_SIGNATURE=true` for production evidence ingestion.

## Startup Order

1. PostgreSQL
2. NATS
3. Qdrant
4. Vault
5. Governance
6. Policy engine
7. Evidence engine
8. Agents
9. Audit
10. Approval workflow
11. Execution gateway
12. Orchestrator
13. Prometheus and other observability services

## GR-011 Pre-Deployment Checklist

- [ ] D1 AI Model Risk owner named.
- [ ] D2 Deployment Risk / EAAP Governance Authority named.
- [ ] D3 AI Operational Risk / Platform Operations owner named.
- [ ] Security owner confirms production identity mode.
- [ ] Domain owners confirm connector contract ownership.

## Stopping The Platform

```powershell
docker compose down
```

Destructive teardown:

```powershell
docker compose down -v
```
