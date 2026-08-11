# EAAP Control Plane — Installation Guide

**Version:** 1.0  
**Platform:** Linux, macOS, Windows (WSL2 or PowerShell)  
**Date:** 2026-05-16

---

## Contents

1. [Prerequisites](#1-prerequisites)
2. [Get the Code](#2-get-the-code)
3. [Track A — Tests and Example Workflow (no Docker)](#track-a--tests-and-example-workflow-no-docker)
4. [Track B — Full Platform Stack (Docker Compose)](#track-b--full-platform-stack-docker-compose)
5. [Track C — Kubernetes Production Deployment](#track-c--kubernetes-production-deployment)
6. [Track D — UI Development](#track-d--ui-development)
7. [Air-Gapped Installation](#air-gapped-installation)
8. [Verify the Installation](#verify-the-installation)
9. [Troubleshooting](#troubleshooting)

---

## 1. Prerequisites

### Required for all tracks

| Tool | Minimum Version | Check |
|------|----------------|-------|
| Python | 3.12 | `python --version` |
| pip | 23.0 | `pip --version` |

### Required for Track B (Docker stack)

| Tool | Minimum Version | Check |
|------|----------------|-------|
| Docker | 24.0 | `docker --version` |
| Docker Compose | 2.20 (V2) | `docker compose version` |

> **Windows:** Use Docker Desktop with WSL2 backend, or install Docker in WSL2 directly.

### Required for Track C (Kubernetes)

| Tool | Minimum Version | Check |
|------|----------------|-------|
| kubectl | 1.28 | `kubectl version --client` |
| kustomize | 5.0 (or kubectl built-in) | `kubectl kustomize --help` |

### Required for Track D (UI)

| Tool | Minimum Version | Check |
|------|----------------|-------|
| Node.js | 20 LTS | `node --version` |
| npm | 9.0 | `npm --version` |

---

## 2. Get the Code

```bash
# Clone or copy the repository
git clone <your-repo-url> eaap-control-plane
cd eaap-control-plane

# Verify you are in the correct directory
ls
# You should see: shared/ orchestrator/ governance/ execution-gateway/
#                 agents/ audit/ approval-workflow/ policy-engine/
#                 evidence-engine/ ui/ docs/ deployments/ docker-compose.yml
```

---

## Track A — Tests and Example Workflow (no Docker)

This track runs the governance engine tests and the Nutanix orchestration workflow locally.
**No Docker or external services required.**

### Step 1 — Install Python dependencies

```bash
# From the eaap-control-plane/ directory:

# Option 1: Install from requirements-dev.txt (fastest)
pip install -r requirements-dev.txt

# Option 2: Install each service package in editable mode
pip install -e shared/
pip install -e governance/
pip install -e orchestrator/
pip install -e execution-gateway/
pip install -e agents/
pip install -e audit/
pip install -e approval-workflow/
pip install -e policy-engine/
```

> **Windows note:** If you see `pip: command not found`, use `python -m pip` instead.
> If you use a virtual environment (recommended):
> ```
> python -m venv .venv
> .venv\Scripts\activate     # Windows
> source .venv/bin/activate  # Linux/macOS
> pip install -r requirements-dev.txt
> ```

### Step 2 — Run the test suite

```bash
python -m pytest -v
```

Expected output:
```
governance/tests/test_governance_engine.py::TestGR001::test_passes_with_valid_request PASSED
...
execution-gateway/tests/test_token_validator.py::TestTokenValidator::test_completed_token_idempotency_blocked PASSED
approval-workflow/tests/test_approval_execution_token.py::test_approved_request_issues_scoped_execution_token PASSED

36 passed in 0.7s
```

All 36 tests must pass before proceeding.

### Step 3 — Run the example orchestration workflow

```bash
# Windows PowerShell
$env:PYTHONIOENCODING="utf-8"; python examples/workflows/nutanix_cluster_expansion.py

# Linux / macOS / WSL2
PYTHONIOENCODING=utf-8 python examples/workflows/nutanix_cluster_expansion.py
```

Expected output includes:
- All 11 governing rules evaluated (GR-001 to GR-011)
- GR-009 correctly blocks (no rollback plan provided — correct behaviour)
- CAB integration payload generated for CHG0012345
- Structured approver summary

Track A is complete. The core governance, orchestration, and execution gateway are working.

---

## Track B — Full Platform Stack (Docker Compose)

This track starts all services: orchestrator, governance, execution gateway, audit service,
PostgreSQL, NATS, Qdrant, Vault, Prometheus, Grafana, and the OpenTelemetry collector.

### Step 1 — Configure environment

```bash
# Copy the example environment file
cp .env.example .env
```

Open `.env` and set the following secrets (everything else can stay as default for dev):

```bash
# Required: change these values
POSTGRES_PASSWORD=choose-a-strong-password
VAULT_DEV_TOKEN=choose-a-vault-dev-token
JWT_SECRET_KEY=choose-a-long-random-string

# Optional: AI/LLM provider (leave empty to run without LLM in Phase 1)
ANTHROPIC_API_KEY=
# For air-gapped / local LLM:
# LLM_PROVIDER=ollama
# OLLAMA_BASE_URL=http://localhost:11434
```

> **Security:** Never commit `.env` to version control. It is in `.gitignore`.

### Step 2 — Start infrastructure first

```bash
docker compose up -d postgres nats qdrant vault
```

Wait approximately 30 seconds for all health checks to pass:

```bash
docker compose ps
```

All four services should show `healthy` in the Status column.
If any show `starting`, wait 15 more seconds and check again.

### Step 3 — Initialise the database

The PostgreSQL schema is applied automatically on first start via the init script at
`deployments/docker/postgres/init.sql`.

Verify:
```bash
docker compose exec postgres psql -U eaap -d eaap -c "\dt"
```

Expected: 7 tables listed (audit_events, orchestration_requests, orchestration_responses,
governance_decisions, execution_tokens, rollback_plans, approval_requests).

### Step 4 — Start the EAAP services

```bash
docker compose up -d eaap-orchestrator eaap-governance eaap-execution-gateway eaap-audit
```

Wait ~30 seconds, then verify all four services are healthy:

```bash
curl http://localhost:8000/health   # Orchestrator
curl http://localhost:8001/health   # Governance
curl http://localhost:8002/health   # Execution Gateway
curl http://localhost:8003/health   # Audit
```

Each should return:
```json
{"service": "eaap-orchestrator", "version": "1.0.0", "status": "healthy", ...}
```

### Step 5 — Start observability

```bash
docker compose up -d prometheus grafana otel-collector
```

### Step 6 — Verify the full stack

```bash
# All containers should show healthy
docker compose ps

# Run a live API test against the orchestrator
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

The response will include `"governance"` with `"verdict"` and all 11 governing rule evaluations.

### Step 7 — Access the dashboards

| Service | URL | Credentials |
|---------|-----|-------------|
| Orchestrator API docs | http://localhost:8000/docs | — |
| Governance API docs | http://localhost:8001/docs | — |
| Prometheus | http://localhost:9090 | — |
| Grafana | http://localhost:3001 | admin / (value of GRAFANA_PASSWORD in .env) |
| Vault | http://localhost:8200 | Token: (value of VAULT_DEV_TOKEN in .env) |

### Stopping the stack

```bash
# Stop all containers, preserve data volumes
docker compose down

# Stop and remove all data (full reset)
docker compose down -v
```

---

## Track C — Kubernetes Production Deployment

### Prerequisites

- A running Kubernetes cluster (1.28+)
- `kubectl` configured and pointing at the target cluster
- Container images built and pushed to a registry accessible by the cluster

### Step 1 — Build and push images

```bash
# Build all service images
docker build -f deployments/docker/Dockerfile.orchestrator -t your-registry/eaap-orchestrator:1.0.0 .
docker build -f deployments/docker/Dockerfile.governance -t your-registry/eaap-governance:1.0.0 .
docker build -f deployments/docker/Dockerfile.gateway -t your-registry/eaap-gateway:1.0.0 .
docker build -f deployments/docker/Dockerfile.audit -t your-registry/eaap-audit:1.0.0 .

# Push to registry
docker push your-registry/eaap-orchestrator:1.0.0
docker push your-registry/eaap-governance:1.0.0
```

### Step 2 — Create the namespace and secrets

```bash
# Create namespace
kubectl apply -f deployments/kubernetes/base/namespace.yaml

# Create secrets (replace values)
kubectl create secret generic eaap-secrets \
  --namespace eaap \
  --from-literal=POSTGRES_PASSWORD=<your-password> \
  --from-literal=JWT_SECRET_KEY=<your-jwt-secret> \
  --from-literal=VAULT_URL=<your-vault-url> \
  --from-literal=DATABASE_URL=<your-db-url>
```

### Step 3 — Deploy with kustomize

```bash
# Development overlay (2 replicas)
kubectl apply -k deployments/kubernetes/overlays/dev/

# Production overlay (3 replicas, WARNING log level)
kubectl apply -k deployments/kubernetes/overlays/prod/
```

### Step 4 — Verify pods

```bash
kubectl get pods -n eaap
kubectl get services -n eaap

# Check orchestrator health
kubectl port-forward svc/eaap-orchestrator 8000:8000 -n eaap
curl http://localhost:8000/health
```

---

## Track D — UI Development

### Step 1 — Install Node.js dependencies

```bash
cd ui/
npm install
```

### Step 2 — Start the development server

```bash
# The UI development server proxies API calls to the backend services.
# Requires Track B services to be running (ports 8000, 8003, 8004).
npm run dev
```

The UI is available at http://localhost:3000.

### Step 3 — Build for production

```bash
npm run build
# Output in ui/dist/ — serve with any static file server or nginx
```

---

## Air-Gapped Installation

For environments with no internet access:

### Python packages

```bash
# On an internet-connected machine, download all wheels:
pip download -r requirements-dev.txt -d ./offline-packages/
pip download pydantic structlog fastapi uvicorn pytest pytest-asyncio -d ./offline-packages/

# Transfer offline-packages/ to the air-gapped machine, then:
pip install --no-index --find-links ./offline-packages/ -r requirements-dev.txt
```

### Docker images

```bash
# On internet-connected machine:
docker compose pull
docker save $(docker compose config --images | tr '\n' ' ') | gzip > eaap-images.tar.gz

# Transfer and load on air-gapped machine:
docker load < eaap-images.tar.gz
```

### Local LLM (replaces Anthropic API)

```bash
# In .env, set:
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434

# Pull model once (on internet), save and transfer:
ollama pull mistral
```

---

## Verify the Installation

Run these checks in order. Each must pass before the next.

```bash
# 1. Python syntax check (all 77 Python files)
python -c "
import ast, os, sys
errors = []
for root, dirs, files in os.walk('.'):
    dirs[:] = [d for d in dirs if d not in ('__pycache__', '.venv', 'node_modules')]
    for f in files:
        if f.endswith('.py'):
            try:
                ast.parse(open(os.path.join(root, f), encoding='utf-8').read())
            except SyntaxError as e:
                errors.append(str(e))
print(f'{len(errors)} syntax errors' if errors else 'All files OK')
"

# 2. Unit tests (28 tests, no Docker required)
python -m pytest -v

# 3. Example orchestration workflow
PYTHONIOENCODING=utf-8 python examples/workflows/nutanix_cluster_expansion.py

# 4. Docker stack health (requires Track B)
curl -sf http://localhost:8000/health && echo "Orchestrator OK"
curl -sf http://localhost:8001/health && echo "Governance OK"
curl -sf http://localhost:8002/health && echo "Gateway OK"
curl -sf http://localhost:8003/health && echo "Audit OK"

# 5. Live API test (requires Track B)
curl -s -X POST http://localhost:8000/v1/orchestrate/ \
  -H "Content-Type: application/json" \
  -d '{"submitted_by":"test","tenant_id":"test","intent":"test kubernetes cluster health check","context":{"accountability_d2_owner":"ops"}}' \
  | python -m json.tool | grep '"verdict"'
```

---

## Troubleshooting

### `ModuleNotFoundError: No module named 'eaap_shared'`

The shared library is not installed. Run:
```bash
pip install -e shared/
```

### `ModuleNotFoundError: No module named 'eaap_governance'`

```bash
pip install -e governance/
```

### Tests collect but fail with import errors

Install all service packages in editable mode (see Track A, Step 1, Option 2).

### `UnicodeEncodeError` on Windows when running the example

```powershell
$env:PYTHONIOENCODING="utf-8"
python examples/workflows/nutanix_cluster_expansion.py
```

### `docker: 'compose' is not a docker command`

You have Docker Compose V1 (the `docker-compose` binary). Either upgrade to Docker Desktop (which includes V2) or replace `docker compose` with `docker-compose` in all commands.

### PostgreSQL container exits immediately

Check for a port conflict:
```bash
docker compose logs postgres
# Common cause: another PostgreSQL instance is using port 5432
# Fix: change the host port in docker-compose.yml from "5432:5432" to "5433:5432"
```

### `docker compose up` hangs on image pull

You are behind a proxy or in an air-gapped environment. See [Air-Gapped Installation](#air-gapped-installation).

### NATS health check fails

NATS JetStream requires a volume mount. Verify the `nats-data` volume was created:
```bash
docker volume ls | grep nats
```

### Vault is unhealthy

Vault in dev mode starts unsealed. Check:
```bash
docker compose logs vault
# If "Error initialising vault": the VAULT_DEV_TOKEN value in .env may be malformed
# (must not contain spaces or special characters that break shell evaluation)
```

### Grafana shows "No data"

Prometheus must be scraping the services. Verify:
1. EAAP services expose `/metrics` (requires `prometheus-fastapi-instrumentator` to be installed — it is optional in Phase 1)
2. The `eaap-orchestrator`, `eaap-governance` hostnames are resolvable from the `prometheus` container (all services must be on the same Docker network — `eaap-internal`)

---

## Quick Reference

```bash
# Run tests only (no Docker)
python -m pytest -v

# Run example workflow
PYTHONIOENCODING=utf-8 python examples/workflows/nutanix_cluster_expansion.py

# Start full stack
docker compose up -d

# View EAAP service logs
docker compose logs -f eaap-orchestrator eaap-governance

# Stop everything
docker compose down

# Full reset (deletes all data)
docker compose down -v

# API documentation
open http://localhost:8000/docs   # Orchestrator
open http://localhost:8001/docs   # Governance
```
