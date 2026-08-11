# EAAP Control Plane - Development Makefile

.PHONY: help install test lint format security ui-check clean up down logs example

PYTHON := python3
PIP := pip3
PY_PATHS := shared/ governance/ orchestrator/ execution-gateway/ agents/ audit/ approval-workflow/ policy-engine/ evidence-engine/ sdk/

help:
	@echo "EAAP Control Plane - Development Commands"
	@echo ""
	@echo "  make install     Install all service dependencies (dev)"
	@echo "  make test        Run all unit tests"
	@echo "  make test-gov    Run governance engine tests only"
	@echo "  make test-orchestrator Run orchestrator pipeline tests only"
	@echo "  make test-gw     Run execution gateway tests only"
	@echo "  make test-approval Run approval workflow tests only"
	@echo "  make lint        Run ruff linter on all Python code"
	@echo "  make format      Format all Python code with ruff"
	@echo "  make security    Run bandit security scan"
	@echo "  make ui-check    Run UI type check and build"
	@echo "  make up          Start local docker-compose stack"
	@echo "  make down        Stop local docker-compose stack"
	@echo "  make logs        Tail logs from all EAAP services"
	@echo "  make example     Run the Nutanix cluster expansion workflow example"
	@echo "  make clean       Remove build artifacts"

install:
	$(PIP) install -e shared/
	$(PIP) install -e governance/
	$(PIP) install -e orchestrator/
	$(PIP) install -e execution-gateway/
	$(PIP) install -e agents/
	$(PIP) install -e audit/
	$(PIP) install -e approval-workflow/
	$(PIP) install pytest pytest-asyncio ruff structlog

test:
	$(PYTHON) -m pytest governance/tests/ orchestrator/tests/ execution-gateway/tests/ approval-workflow/tests/ -v

test-gov:
	$(PYTHON) -m pytest governance/tests/ -v

test-orchestrator:
	$(PYTHON) -m pytest orchestrator/tests/ -v

test-gw:
	$(PYTHON) -m pytest execution-gateway/tests/ -v

test-approval:
	$(PYTHON) -m pytest approval-workflow/tests/ -v

lint:
	ruff check $(PY_PATHS)

format:
	ruff format $(PY_PATHS)

security:
	bandit -r $(PY_PATHS) -ll

ui-check:
	npm --prefix ui run type-check
	npm --prefix ui run build

up:
	docker compose up -d
	@echo "EAAP Control Plane started:"
	@echo "  Orchestrator:       http://localhost:8000/docs"
	@echo "  Governance:         http://localhost:8001/docs"
	@echo "  Execution Gateway:  http://localhost:8002/docs"
	@echo "  Audit:              http://localhost:8003/docs"
	@echo "  Approval Workflow:  http://localhost:8004/docs"
	@echo "  Prometheus:         http://localhost:9090"
	@echo "  Grafana:            http://localhost:3001"
	@echo "  Vault:              http://localhost:8200"

down:
	docker compose down

logs:
	docker compose logs -f eaap-orchestrator eaap-governance eaap-execution-gateway eaap-audit eaap-approval-workflow

example:
	$(PYTHON) examples/workflows/nutanix_cluster_expansion.py

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
