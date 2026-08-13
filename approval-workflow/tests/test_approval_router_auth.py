"""Route-level tests for approval workflow RBAC boundaries."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_approval.routers import approval_router  # noqa: E402


def test_expire_stale_requires_authenticated_admin_permission(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("AUTH_TRUSTED_PROXY_HEADERS", "false")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    app = FastAPI()
    app.include_router(approval_router.router, prefix="/v1/approvals")

    response = TestClient(app).post("/v1/approvals/admin/expire-stale")

    assert response.status_code == 401
