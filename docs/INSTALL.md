# EAAP Control Plane - Installation Guide

**Version:** 1.2  
**Platform:** Linux, macOS, Windows PowerShell, Git Bash, or WSL2  
**Updated:** 2026-05-27

This guide describes the supported ways to install and verify the EAAP Control Plane reference implementation.

## Prerequisites

Required for local Python:

| Tool | Minimum | Check |
|------|---------|-------|
| Python | 3.12 | `python --version` |
| pip | 23.0 | `python -m pip --version` |
| Git | Any current version | `git --version` |

Required for Docker Compose:

| Tool | Minimum | Check |
|------|---------|-------|
| Docker | 24.0 | `docker --version` |
| Docker Compose | 2.20 | `docker compose version` |

Required for UI development:

| Tool | Minimum | Check |
|------|---------|-------|
| Node.js | 20 LTS | `node --version` |
| npm | 9.0 | `npm --version` |

The Kubernetes manifests are currently a partial scaffold for orchestrator and governance only. Use Docker Compose for a complete local platform stack.

## Get the Code

```bash
git clone --recurse-submodules <your-repo-url> eaap-control-plane
cd eaap-control-plane
```

If you already cloned without submodules:

```bash
git submodule update --init --recursive
```

## Track A - Local Python

This track runs the Python services, tests, and example workflow without Docker.

### 1. Create a Virtual Environment

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Git Bash, Linux, macOS, or WSL2:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

### 2. Install Core Packages

Recommended:

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -e shared/
python -m pip install -e governance/
python -m pip install -e orchestrator/
python -m pip install -e execution-gateway/
python -m pip install -e agents/
python -m pip install -e audit/
python -m pip install -e approval-workflow/
python -m pip install -e policy-engine/
python -m pip install -e evidence-engine/
```

Using `make`:

```bash
make install
```

Evidence Engine dependencies are heavier because they include vector retrieval and
embedding support. If you are working only on orchestration logic, you can defer
the `evidence-engine/` install until you need RAG grounding locally.

Optional SDK package:

```bash
python -m pip install -e sdk/src/eaap_sdk/
```

Or:

```bash
make install-full
```

`evidence-engine/` pulls vector/RAG dependencies such as `sentence-transformers`, so keep it optional unless you need evidence retrieval locally.

### 3. Run Tests

```bash
python -m pytest -v
```

Expected current result:

```text
83 passed
```

Equivalent `make` command:

```bash
make test
```

Focused test targets:

```bash
make test-gov
make test-gw
make test-approval
make test-orchestrator
```

### 4. Run the Example Workflow

PowerShell:

```powershell
$env:PYTHONIOENCODING="utf-8"
python examples/workflows/nutanix_cluster_expansion.py
```

Git Bash, Linux, macOS, or WSL2:

```bash
PYTHONIOENCODING=utf-8 python examples/workflows/nutanix_cluster_expansion.py
```

Expected output includes:

- All 11 governing rules evaluated.
- GR-009 passes because the orchestrator derives a rollback plan before governance evaluation.
- The request escalates according to confidence/approval tier rules.
- A CAB integration payload is generated for the sample change request.

## Track B - Docker Compose Full Stack

This track starts PostgreSQL, NATS, Qdrant, Vault, Prometheus, Grafana, OpenTelemetry Collector, and the implemented EAAP services:

- Orchestrator: `http://localhost:8000`
- Governance: `http://localhost:8001`
- Execution Gateway: `http://localhost:8002`
- Audit: `http://localhost:8003`
- Approval Workflow: `http://localhost:8004`
- Policy Engine: `http://localhost:8005`
- Evidence Engine: `http://localhost:8006`
- Domain Agents: `http://localhost:8010`

### 1. Configure Environment

```bash
cp .env.example .env
```

On PowerShell:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and change at least:

```text
POSTGRES_PASSWORD=choose-a-strong-password
VAULT_DEV_TOKEN=choose-a-vault-dev-token
JWT_SECRET_KEY=choose-a-long-random-string
EAAP_SERVICE_TOKEN=choose-a-long-random-service-token
GRAFANA_PASSWORD=choose-a-grafana-password
```

LLM variables can remain empty for the current deterministic Phase 1 flow.

Optional real domain agent delegation:

```text
EAAP_DOMAIN_AGENT_ENDPOINTS={"vmware":"http://vmware-agent:8080/recommend","netapp":"http://netapp-agent:8080/recommend","commvault":"http://commvault-agent:8080/recommend"}
EAAP_DOMAIN_AGENT_TIMEOUT_SECONDS=10
EAAP_AGENT_INSTRUCTION_DIR=./agents/instructions
```

For your local instruction library on Windows, set:

```text
EAAP_AGENT_INSTRUCTION_DIR=C:/Users/john/OneDrive/00 Personal/AI PoC Rheinmetall/Instructions
```

Each configured agent must accept `POST /recommend` with:

```json
{
  "domain": "vmware",
  "request": {
    "submitted_by": "operator@enterprise.com",
    "tenant_id": "tenant-default",
    "intent": "..."
  }
}
```

The agent must return a canonical `DomainRecommendation`, either directly or
inside `{ "recommendation": { ... } }`. The `domain` and `correlation_id` in the
returned recommendation must match the request. If no endpoints are configured,
the orchestrator uses deterministic local stubs. If endpoints are configured but
a requested domain has no endpoint, orchestration fails closed.

The Docker Compose stack includes the bundled EAAP agent service:

| Service | URL | Purpose |
|---------|-----|---------|
| Domain Agents | http://localhost:8010 | 12 EAAP domain agents exposed through `/recommend` |
| Approval Workflow | http://localhost:8004 | Persistent approval queue and approver decisions |
| Policy Engine | http://localhost:8005 | Organisational policy evaluation wired into orchestration |
| Evidence Engine | http://localhost:8006 | Qdrant-backed evidence retrieval and ingestion |

By default, Docker maps all built-in domains to:

```text
http://eaap-agents:8010/recommend
```

The instruction files are mounted read-only into the container and recorded as
metadata on each recommendation. The full prompt text is not copied into the
recommendation response.

### 2. Start the Stack

```bash
docker compose up -d --build
```

Or:

```bash
make up
```

### 3. Verify Health

```bash
docker compose ps
curl http://localhost:8000/health
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health
curl http://localhost:8004/health
curl http://localhost:8005/health
curl http://localhost:8006/health
```

Each health endpoint should return `status: healthy`.

The PostgreSQL schema is initialized automatically from:

```text
deployments/docker/postgres/init.sql
```

Docker also records the baseline schema version from:

```text
deployments/docker/postgres/migrations/001_baseline_schema_version.sql
```

Validate migration file ordering before release:

```bash
python scripts/validate_postgres_migrations.py
```

For existing PostgreSQL databases, apply pending migrations with:

```bash
DATABASE_URL=postgresql+asyncpg://eaap:<password>@localhost:5432/eaap \
  python scripts/apply_postgres_migrations.py
```

Verify tables:

```bash
docker compose exec postgres psql -U eaap -d eaap -c "\dt"
```

Expected tables:

- `schema_migrations`
- `audit_events`
- `orchestration_requests`
- `orchestration_responses`
- `governance_decisions`
- `execution_tokens`
- `rollback_plans`
- `approval_requests`

### 4. Live API Test

```bash
curl -X POST http://localhost:8000/v1/orchestrate/ \
  -H "Content-Type: application/json" \
  -d '{
    "submitted_by": "operator@enterprise.com",
    "tenant_id": "tenant-demo",
    "intent": "Assess Nutanix cluster capacity for storage expansion",
    "context": {
      "accountability_d2_owner": "platform-ops",
      "environment": "staging"
    }
  }'
```

The response should include a governance verdict and all 11 rule evaluations.

Search persisted orchestration history:

```bash
curl "http://localhost:8000/v1/orchestrate?tenant_id=tenant-demo&q=CHG0012345"
```

Retrieve a persisted result:

```bash
curl "http://localhost:8000/v1/orchestrate/<correlation_id>?tenant_id=tenant-demo"
```

The UI History Search view uses these endpoints to search by correlation ID,
change request, user, intent text, decision, or governance verdict.

### 5. Useful URLs

| Service | URL | Notes |
|---------|-----|-------|
| Orchestrator API docs | http://localhost:8000/docs | Swagger UI |
| Governance API docs | http://localhost:8001/docs | Swagger UI |
| Execution Gateway API docs | http://localhost:8002/docs | Swagger UI |
| Audit API docs | http://localhost:8003/docs | Swagger UI |
| Approval API docs | http://localhost:8004/docs | Swagger UI |
| Policy API docs | http://localhost:8005/docs | Swagger UI |
| Evidence API docs | http://localhost:8006/docs | Swagger UI |
| Domain Agents | http://localhost:8010 | Health, capabilities, and `/recommend` |
| Prometheus | http://localhost:9090 | Metrics |
| Grafana | http://localhost:3001 | `admin` / `GRAFANA_PASSWORD` |
| Vault | http://localhost:8200 | `VAULT_DEV_TOKEN` |
| NATS monitoring | http://localhost:8222 | JetStream monitoring |
| OTEL collector | http://localhost:4318 | OTLP HTTP |

### 6. Runtime Settings

The operator UI includes a Settings page at:

```text
http://localhost:3000/settings
```

If port `3000` is unavailable or reserved on the workstation, start Vite on an
alternate local port such as `3400` and use `http://127.0.0.1:3400/settings`.

The Settings page combines:

- browser-local operator defaults such as tenant, user, default environment, default urgency, approval filter, and history result limit
- browser-local Local Users profiles for creating and switching development console identities, tenants, and EAAP roles
- sub-sections for Configuration, Operator Defaults, Local Users, Enterprise Ecosystem, Services, Identity, RBAC, ITSM, Evidence, and Vendors
- read-only runtime diagnostics from the orchestrator at `GET /v1/settings/runtime`
- masked secret status for database, JWT, ServiceNow, Jira, and Qdrant credentials
- enterprise ecosystem visibility for ServiceNow, Jira, SIEM, CMDB, PAM, secrets manager, GitOps, CI/CD, monitoring, evidence store, NATS, and vendor telemetry
- per-integration edit forms backed by `PUT /v1/settings/integrations/{integration_id}`

Secret values are never returned to the UI. Only configured/unset status is shown.
Secret inputs are write-only: leave a configured secret blank to keep the existing value.

Local Users are development-console profiles stored in the browser. Activating a
profile updates the `X-EAAP-User`, `X-EAAP-Tenant`, and `X-EAAP-Roles` headers
used by the local/advisory workflow. Production deployments should use OIDC,
LDAP/AD, Entra ID, or trusted upstream identity headers instead of browser-local
profiles.

### 7. Stop or Reset

```bash
docker compose down
```

Full reset, including volumes:

```bash
docker compose down -v
```

## Track C - UI Development

The UI is a Vite/React app.

```bash
cd ui
npm install
npm run dev
```

The UI runs at:

```text
http://localhost:3000
```

If the default Vite port is unavailable, run:

```bash
npm exec vite -- --host 127.0.0.1 --port 3400
```

Then open:

```text
http://127.0.0.1:3400
```

Build:

```bash
npm run build
```

## Track D - Kubernetes Scaffold

The Kubernetes manifests provide a complete platform scaffold for the EAAP
control-plane services and local stateful dependencies:

- orchestrator, governance, execution gateway, audit, approval workflow, policy engine, evidence engine, and agents
- PostgreSQL, NATS, Qdrant, Vault, and Prometheus
- shared ConfigMap, example Secret, service health probes, and namespace NetworkPolicy

Treat these manifests as a production-starting scaffold. Before live production
use, replace `secret.example.yaml`, configure your storage classes, set the
production DNS name and certificate issuer, and integrate your enterprise secret
manager or Vault injector.

The base overlay keeps `EAAP_ENV=development` and `EAAP_RBAC_MODE=advisory`
for local/platform validation. Production-like values of `EAAP_ENV`
(`prod`, `production`, `stage`, `staging`, or `uat`) default RBAC to enforcing
when `EAAP_RBAC_MODE` is not explicitly set. In enforcing mode, requests must
provide a verified bearer JWT, trusted proxy identity headers, or a valid
`X-EAAP-Service`/`X-EAAP-Service-Token` pair for service-to-service calls.

The production overlay sets `EAAP_ENV=production`, `EAAP_RBAC_MODE=enforcing`,
enables trusted proxy identity headers, sets `EAAP_SECRET_STORAGE_MODE=vault`,
and includes an nginx/cert-manager mTLS ingress scaffold. Replace
`eaap.example.com`, `enterprise-ca`, and `eaap-client-ca` with site-owned values
before applying to a real cluster. It also sets `EVIDENCE_REQUIRE_SIGNATURE=true`,
so production evidence ingestion requires `EVIDENCE_INGESTION_SIGNING_KEY` and
signed document provenance.

Current production overlay:

```bash
kubectl apply -k deployments/kubernetes/overlays/prod/
```

Base deploy:

```bash
kubectl apply -k deployments/kubernetes/base/
```

## Air-Gapped Installation

Python packages:

```bash
python -m pip download -r requirements-dev.txt -d offline-packages/
python -m pip download -e shared/ -e governance/ -e orchestrator/ -e execution-gateway/ \
  -e agents/ -e audit/ -e approval-workflow/ -e policy-engine/ -d offline-packages/
```

Install offline:

```bash
python -m pip install --no-index --find-links offline-packages/ -r requirements-dev.txt
python -m pip install --no-index --find-links offline-packages/ -e shared/ -e governance/ \
  -e orchestrator/ -e execution-gateway/ -e agents/ -e audit/ -e approval-workflow/ -e policy-engine/
```

Docker images:

```bash
docker compose pull
docker compose build
docker save $(docker compose config --images | tr '\n' ' ') | gzip > eaap-images.tar.gz
```

Load offline:

```bash
docker load < eaap-images.tar.gz
```

For local/offline LLM experiments:

```text
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
```

## Troubleshooting

### `ModuleNotFoundError: No module named 'eaap_shared'`

Install the local packages:

```bash
python -m pip install -e shared/
```

### `ModuleNotFoundError: No module named 'pydantic'` or `structlog`

Install dev dependencies inside the active environment:

```bash
python -m pip install -r requirements-dev.txt
```

Make sure `python` and `python -m pip` point to the same virtual environment:

```bash
python -c "import sys; print(sys.executable)"
python -m pip --version
```

### PowerShell cannot run `Activate.ps1`

Use:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

### `make` is not available on Windows

Run the `python -m pip`, `python -m pytest`, and `docker compose` commands directly, or use Git Bash/WSL2.

### Docker services are unhealthy

Check logs:

```bash
docker compose logs postgres
docker compose logs eaap-orchestrator
```

Common causes:

- Port conflict on `5432`, `8000`, `8001`, `8002`, `8003`, `8200`, `9090`, or `3001`.
- Docker Desktop is not running.
- `.env` contains malformed values with spaces or shell-breaking characters.

### Grafana has no data

Prometheus/Grafana are wired in Docker Compose, but service `/metrics` instrumentation is still lightweight in this phase. Confirm Prometheus targets first:

```text
http://localhost:9090/targets
```

## Quick Reference

```bash
# Local install
python -m venv .venv
source .venv/bin/activate
make install
make test
PYTHONIOENCODING=utf-8 python examples/workflows/nutanix_cluster_expansion.py

# Docker
cp .env.example .env
docker compose up -d --build
docker compose ps
docker compose logs -f eaap-orchestrator eaap-governance eaap-execution-gateway eaap-audit eaap-approval-workflow eaap-policy-engine eaap-evidence-engine eaap-agents
docker compose down
```
