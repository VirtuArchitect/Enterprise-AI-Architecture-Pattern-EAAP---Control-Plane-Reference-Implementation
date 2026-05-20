# RB-001: EAAP Control Plane Platform Startup

**Document ID:** EAAP-CP-RB-001  
**Version:** 1.0  
**Date:** 2026-05-16  

---

## Prerequisites

- Docker and Docker Compose installed
- `.env` file created from `.env.example` with secrets filled
- Ports 8000–8003, 5432, 4222, 6333, 8200, 9090, 3001 available

---

## Local Development Startup

```bash
# 1. Copy and configure environment
cp .env.example .env
# Edit .env: set POSTGRES_PASSWORD, VAULT_DEV_TOKEN, JWT_SECRET_KEY

# 2. Start infrastructure first
docker compose up -d postgres nats qdrant vault
# Wait for health checks to pass (~30 seconds)

# 3. Verify infrastructure
docker compose ps
# All services should show: healthy

# 4. Start EAAP services
docker compose up -d eaap-orchestrator eaap-governance eaap-execution-gateway eaap-audit

# 5. Start observability
docker compose up -d prometheus grafana otel-collector

# 6. Verify all services
curl http://localhost:8000/health  # Orchestrator
curl http://localhost:8001/health  # Governance
curl http://localhost:8002/health  # Gateway (if deployed)
curl http://localhost:8003/health  # Audit
```

## Service Health Endpoints

| Service | URL |
|---------|-----|
| Orchestrator | http://localhost:8000/health |
| Governance | http://localhost:8001/health |
| Execution Gateway | http://localhost:8002/health |
| Audit | http://localhost:8003/health |
| Prometheus | http://localhost:9090/-/healthy |
| Grafana | http://localhost:3001/api/health |
| Vault | http://localhost:8200/v1/sys/health |
| NATS | http://localhost:8222/healthz |

## Startup Order

```
1. postgres (dependency for all services)
2. nats     (event bus)
3. qdrant   (vector store - evidence engine)
4. vault    (secrets)
5. eaap-governance  (no upstream service dependencies)
6. eaap-orchestrator (depends on governance)
7. eaap-execution-gateway (depends on vault)
8. eaap-audit (depends on postgres)
9. eaap-approval-workflow
10. eaap-policy-engine
11. eaap-evidence-engine (depends on qdrant)
12. prometheus, grafana, otel-collector
```

## GR-011 Pre-Deployment Checklist

Before first production deployment, confirm all three accountability domain owners are named:

- [ ] D1 (AI Model Risk): AI vendor confirmed, ASL tier reviewed, TBM-D-001 assessment complete
- [ ] D2 (Deployment Risk): EAAP Governance Authority named (organisation + contact)
- [ ] D3 (AI Operational Risk): Platform Operations team named, SOC escalation path confirmed

**GR-011 blocks production deployment if D2 owner is absent from all requests.**

---

## Stopping the Platform

```bash
# Graceful stop (preserves data volumes)
docker compose down

# Full teardown including data volumes (DESTRUCTIVE)
docker compose down -v
```
