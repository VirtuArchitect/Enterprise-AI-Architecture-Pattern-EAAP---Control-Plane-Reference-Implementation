# EAAP Control Plane - Development Makefile

.PHONY: help install test lint format clean up down logs example

PYTHON := python3
PIP := pip3

help:
	@echo "EAAP Control Plane - Development Commands"
	@echo ""
	@echo "  make install     Install all service dependencies (dev)"
	@echo "  make test        Run all unit tests"
	@echo "  make test-gov    Run governance engine tests only"
	@echo "  make test-gw     Run execution gateway tests only"
	@echo "  make lint        Run ruff linter on all Python code"
	@echo "  make format      Format all Python code with ruff"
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
	$(PIP) install pytest pytest-asyncio ruff structlog

test:
	$(PYTHON) -m pytest governance/tests/ execution-gateway/tests/ -v

test-gov:
	$(PYTHON) -m pytest governance/tests/ -v

test-gw:
	$(PYTHON) -m pytest execution-gateway/tests/ -v

lint:
	ruff check shared/ governance/ orchestrator/ execution-gateway/ agents/ audit/

format:
	ruff format shared/ governance/ orchestrator/ execution-gateway/ agents/ audit/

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

example:
	$(PYTHON) examples/workflows/nutanix_cluster_expansion.py

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
