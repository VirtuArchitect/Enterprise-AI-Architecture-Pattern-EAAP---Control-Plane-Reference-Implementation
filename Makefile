# EAAP Control Plane - Development Makefile

.PHONY: help install install-full test test-gov test-gw test-approval test-orchestrator lint format clean up down logs smoke-control-plane validate-migrations validate-kubernetes validate-production release-evidence migrate-postgres example

PYTHON ?= python
PIP ?= $(PYTHON) -m pip

help:
	@echo "EAAP Control Plane - Development Commands"
	@echo ""
	@echo "  make install     Install all service dependencies (dev)"
	@echo "  make install-full Install optional evidence engine and SDK packages too"
	@echo "  make test        Run all unit tests"
	@echo "  make test-gov    Run governance engine tests only"
	@echo "  make test-gw     Run execution gateway tests only"
	@echo "  make test-approval Run approval workflow tests only"
	@echo "  make test-orchestrator Run orchestrator tests only"
	@echo "  make lint        Run ruff linter on all Python code"
	@echo "  make format      Format all Python code with ruff"
	@echo "  make up          Start local docker-compose stack"
	@echo "  make down        Stop local docker-compose stack"
	@echo "  make logs        Tail logs from all EAAP services"
	@echo "  make smoke-control-plane Run Docker control-plane spine smoke test"
	@echo "  make validate-migrations Validate PostgreSQL migration files"
	@echo "  make validate-kubernetes Validate Kubernetes manifest readiness"
	@echo "  make validate-production Validate production readiness artifacts"
	@echo "  make release-evidence VERSION=vX.Y.Z Generate release evidence checklist"
	@echo "  make migrate-postgres Apply PostgreSQL migrations using DATABASE_URL"
	@echo "  make example     Run the Nutanix cluster expansion workflow example"
	@echo "  make clean       Remove build artifacts"

install:
	$(PIP) install -r requirements-dev.txt
	$(PIP) install -e shared/
	$(PIP) install -e governance/
	$(PIP) install -e orchestrator/
	$(PIP) install -e execution-gateway/
	$(PIP) install -e agents/
	$(PIP) install -e audit/
	$(PIP) install -e approval-workflow/
	$(PIP) install -e policy-engine/

install-full: install
	$(PIP) install -e evidence-engine/
	$(PIP) install -e sdk/src/eaap_sdk/

test:
	$(PYTHON) -m pytest -v

test-gov:
	$(PYTHON) -m pytest governance/tests/ -v

test-gw:
	$(PYTHON) -m pytest execution-gateway/tests/ -v

test-approval:
	$(PYTHON) -m pytest approval-workflow/tests/ -v

test-orchestrator:
	$(PYTHON) -m pytest orchestrator/tests/ -v

lint:
	ruff check shared/ governance/ orchestrator/ execution-gateway/ agents/ audit/ approval-workflow/ policy-engine/

format:
	ruff format shared/ governance/ orchestrator/ execution-gateway/ agents/ audit/ approval-workflow/ policy-engine/

up:
	docker compose up -d
	@echo "EAAP Control Plane started:"
	@echo "  Orchestrator:       http://localhost:8000/docs"
	@echo "  Governance:         http://localhost:8001/docs"
	@echo "  Execution Gateway:  http://localhost:8002/docs"
	@echo "  Audit:              http://localhost:8003/docs"
	@echo "  Prometheus:         http://localhost:9090"
	@echo "  Grafana:            http://localhost:3001"
	@echo "  Vault:              http://localhost:8200"

down:
	docker compose down

logs:
	docker compose logs -f eaap-orchestrator eaap-governance eaap-execution-gateway eaap-audit

smoke-control-plane:
	$(PYTHON) scripts/smoke_control_plane.py

validate-migrations:
	$(PYTHON) scripts/validate_postgres_migrations.py

validate-kubernetes:
	$(PYTHON) scripts/validate_kubernetes_manifests.py

validate-production:
	$(PYTHON) scripts/validate_production_runtime.py

release-evidence:
	$(PYTHON) scripts/generate_release_evidence.py --version $(VERSION)

migrate-postgres:
	$(PYTHON) scripts/apply_postgres_migrations.py

example:
	$(PYTHON) examples/workflows/nutanix_cluster_expansion.py

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
