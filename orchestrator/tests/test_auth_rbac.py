"""Tests for shared RBAC enforcement used by Phase 4 endpoints."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import sys
import time
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))

from eaap_shared.auth import ActorContext, enforce_tenant, require_permission  # noqa: E402


def _jwt(payload: dict, secret: str) -> str:
    def enc(value: dict | bytes) -> str:
        raw = value if isinstance(value, bytes) else json.dumps(value, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    header = enc({"alg": "HS256", "typ": "JWT"})
    body = enc(payload)
    sig = hmac.new(secret.encode(), f"{header}.{body}".encode(), hashlib.sha256).digest()
    return f"{header}.{body}.{enc(sig)}"


def test_enforcing_mode_denies_missing_permission(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("AUTH_TRUSTED_PROXY_HEADERS", "true")

    app = FastAPI()

    @app.get("/admin")
    def admin(_: ActorContext = Depends(require_permission("platform:config:manage"))):
        return {"ok": True}

    response = TestClient(app).get(
        "/admin",
        headers={
            "x-eaap-user": "operator@example.com",
            "x-eaap-tenant": "tenant-a",
            "x-eaap-roles": "orchestrator-user",
        },
    )

    assert response.status_code == 403


def test_enforcing_mode_allows_role_permission(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("AUTH_TRUSTED_PROXY_HEADERS", "true")

    app = FastAPI()

    @app.get("/admin")
    def admin(actor: ActorContext = Depends(require_permission("platform:config:manage"))):
        return {"subject": actor.subject}

    response = TestClient(app).get(
        "/admin",
        headers={
            "x-eaap-user": "admin@example.com",
            "x-eaap-tenant": "tenant-a",
            "x-eaap-roles": "platform-admin",
        },
    )

    assert response.status_code == 200
    assert response.json()["subject"] == "admin@example.com"


def test_hs256_jwt_roles_are_verified(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    token = _jwt(
        {
            "sub": "cab@example.com",
            "tenant_id": "tenant-a",
            "eaap_roles": ["approver-tier2"],
            "exp": int(time.time()) + 300,
        },
        "test-secret",
    )

    app = FastAPI()

    @app.get("/approve")
    def approve(actor: ActorContext = Depends(require_permission("approval:request:decide:tier2"))):
        return {"tenant": actor.tenant_id}

    response = TestClient(app).get("/approve", headers={"authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["tenant"] == "tenant-a"


def test_production_like_environment_defaults_to_enforcing(monkeypatch):
    monkeypatch.delenv("EAAP_RBAC_MODE", raising=False)
    monkeypatch.setenv("EAAP_ENV", "production")
    monkeypatch.setenv("AUTH_TRUSTED_PROXY_HEADERS", "false")

    app = FastAPI()

    @app.get("/requests")
    def requests(_: ActorContext = Depends(require_permission("orchestrator:request:submit"))):
        return {"ok": True}

    response = TestClient(app).get("/requests")

    assert response.status_code == 401


def test_enforcing_trusted_headers_require_complete_identity(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("AUTH_TRUSTED_PROXY_HEADERS", "true")

    app = FastAPI()

    @app.get("/requests")
    def requests(_: ActorContext = Depends(require_permission("orchestrator:request:submit"))):
        return {"ok": True}

    response = TestClient(app).get(
        "/requests",
        headers={
            "x-eaap-user": "operator@example.com",
            "x-eaap-roles": "orchestrator-user",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Authenticated identity is missing a tenant."


def test_enforcing_rejects_expired_jwt(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret")
    token = _jwt(
        {
            "sub": "operator@example.com",
            "tenant_id": "tenant-a",
            "eaap_roles": ["orchestrator-user"],
            "exp": int(time.time()) - 1,
        },
        "test-secret",
    )

    app = FastAPI()

    @app.get("/requests")
    def requests(_: ActorContext = Depends(require_permission("orchestrator:request:submit"))):
        return {"ok": True}

    response = TestClient(app).get("/requests", headers={"authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert "expired" in response.json()["detail"]


def test_service_token_maps_to_service_roles(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("EAAP_SERVICE_TOKEN", "service-secret")

    app = FastAPI()

    @app.post("/audit")
    def audit(actor: ActorContext = Depends(require_permission("audit:event:write"))):
        return {"subject": actor.subject, "tenant": actor.tenant_id}

    response = TestClient(app).post(
        "/audit",
        headers={
            "x-eaap-service": "eaap-orchestrator",
            "x-eaap-service-token": "service-secret",
            "x-eaap-tenant": "tenant-a",
        },
    )

    assert response.status_code == 200
    assert response.json() == {"subject": "service:eaap-orchestrator", "tenant": "tenant-a"}


def test_enforcing_blocks_cross_tenant_access(monkeypatch):
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("AUTH_TRUSTED_PROXY_HEADERS", "true")

    app = FastAPI()

    @app.get("/tenant/{tenant_id}")
    def tenant_view(
        tenant_id: str,
        actor: ActorContext = Depends(require_permission("audit:event:read:own")),
    ):
        enforce_tenant(actor, tenant_id)
        return {"ok": True}

    response = TestClient(app).get(
        "/tenant/tenant-b",
        headers={
            "x-eaap-user": "operator@example.com",
            "x-eaap-tenant": "tenant-a",
            "x-eaap-roles": "orchestrator-user",
        },
    )

    assert response.status_code == 403
