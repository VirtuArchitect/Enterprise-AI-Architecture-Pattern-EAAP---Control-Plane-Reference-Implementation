# Installation and Runtime

Tags: #eaap #installation #runtime

Canonical guide: [docs/INSTALL.md](../docs/INSTALL.md)

## Local Python Track

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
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
python -m pytest
```

Expected validation:

```text
38 passed
```

## Docker Compose Track

```powershell
Copy-Item .env.example .env
docker compose up -d --build
docker compose ps
```

## Health Checks

```powershell
curl http://localhost:8000/health
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health
curl http://localhost:8004/health
curl http://localhost:8005/health
curl http://localhost:8006/health
curl http://localhost:8010/health
```

## UI

```powershell
cd ui
npm install
npm run dev
```

UI URL:

```text
http://localhost:3000
```

## Rebuild Guidance

Rebuild after changes to Python services, Dockerfiles, dependencies, or compose environment:

```powershell
docker compose up -d --build eaap-orchestrator eaap-agents eaap-approval-workflow eaap-policy-engine eaap-evidence-engine
```

Full rebuild:

```powershell
docker compose up -d --build
```

## Database Initialization

The PostgreSQL schema initializes from:

```text
deployments/docker/postgres/init.sql
```

Do not execute that file directly in PowerShell. It is mounted into PostgreSQL and run by the container entrypoint on first database creation.

