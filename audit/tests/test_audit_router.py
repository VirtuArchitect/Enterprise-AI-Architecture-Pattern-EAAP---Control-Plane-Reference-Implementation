"""Route-level tests for audit tenant scoping."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_audit.routers import audit_router  # noqa: E402


async def fake_session():
    yield object()


def test_chain_lookup_requires_tenant_for_own_audit_reader(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "advisory")
    monkeypatch.setenv("EAAP_RBAC_DEFAULT_ROLE", "orchestrator-user")
    app = FastAPI()
    app.include_router(audit_router.router, prefix="/v1/audit")
    app.dependency_overrides[audit_router.get_session_dep] = fake_session

    response = TestClient(app).get("/v1/audit/events/correlation-001/chain")

    assert response.status_code == 400
    assert response.json()["detail"] == "tenant_id is required for tenant-scoped audit chain lookups."
