"""Tests for masked runtime settings diagnostics."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_orchestrator.routers import settings_router  # noqa: E402

router = settings_router.router


def test_runtime_settings_masks_secrets(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://eaap:secret@localhost/eaap")
    monkeypatch.setenv("SERVICENOW_PASSWORD", "do-not-leak")
    monkeypatch.setenv("POLICY_SERVICE_URL", "http://policy:8005")

    app = FastAPI()
    app.include_router(router, prefix="/v1/settings")

    response = TestClient(app).get("/v1/settings/runtime")

    assert response.status_code == 200
    body = response.json()
    assert body["service"] == "eaap-orchestrator"
    rendered = str(body)
    assert "do-not-leak" not in rendered
    assert "postgresql+asyncpg://eaap:secret" not in rendered
    assert "configured" in rendered
    assert "http://policy:8005" in rendered


def test_runtime_settings_exposes_enterprise_integration_inventory(monkeypatch):
    monkeypatch.setenv("SIEM_PROVIDER", "splunk")
    monkeypatch.setenv("SIEM_URL", "https://splunk.example.local")
    monkeypatch.setenv("SERVICENOW_URL", "https://example.service-now.com")

    app = FastAPI()
    app.include_router(router, prefix="/v1/settings")

    response = TestClient(app).get("/v1/settings/runtime")

    assert response.status_code == 200
    integrations = response.json()["integrations"]
    names = {item["name"] for item in integrations}
    assert {
        "ServiceNow",
        "SIEM",
        "CMDB",
        "PAM",
        "Secrets Manager",
        "GitOps",
        "CI/CD",
        "Monitoring",
    }.issubset(names)

    siem = next(item for item in integrations if item["integration_id"] == "siem")
    assert siem["status"] == "partial"
    assert "SIEM_TOKEN" in siem["missing_keys"]


def test_update_integration_settings_persists_masked_values(monkeypatch, tmp_path):
    monkeypatch.setattr(settings_router, "CONFIG_PATH", tmp_path / "runtime-config.json")

    app = FastAPI()
    app.include_router(router, prefix="/v1/settings")

    response = TestClient(app).put(
        "/v1/settings/integrations/servicenow",
        json={
            "values": {
                "ITSM_PROVIDER": "servicenow",
                "SERVICENOW_URL": "https://example.service-now.com",
                "SERVICENOW_USERNAME": "svc-eaap",
                "SERVICENOW_PASSWORD": "super-secret",
            }
        },
    )

    assert response.status_code == 200
    assert "SERVICENOW_PASSWORD" in response.json()["saved_keys"]

    runtime = TestClient(app).get("/v1/settings/runtime").json()
    rendered = str(runtime)
    assert "super-secret" not in rendered
    servicenow = next(
        item for item in runtime["integrations"] if item["integration_id"] == "servicenow"
    )
    assert servicenow["status"] == "configured"
    assert servicenow["endpoint"] == "https://example.service-now.com"


def test_update_section_settings_persists_allowed_values(monkeypatch, tmp_path):
    monkeypatch.setattr(settings_router, "CONFIG_PATH", tmp_path / "runtime-config.json")

    app = FastAPI()
    app.include_router(router, prefix="/v1/settings")

    response = TestClient(app).put(
        "/v1/settings/sections/identity",
        json={
            "values": {
                "OIDC_ISSUER_URL": "https://login.example.local/realms/eaap",
                "OIDC_CLIENT_ID": "eaap-control-plane",
                "JWT_SECRET_KEY": "do-not-render",
            }
        },
    )

    assert response.status_code == 200
    assert response.json()["saved_keys"] == [
        "OIDC_ISSUER_URL",
        "OIDC_CLIENT_ID",
        "JWT_SECRET_KEY",
    ]

    runtime = TestClient(app).get("/v1/settings/runtime").json()
    rendered = str(runtime)
    assert "do-not-render" not in rendered
    identity = next(section for section in runtime["sections"] if section["section_id"] == "identity")
    issuer = next(item for item in identity["items"] if item["key"] == "OIDC_ISSUER_URL")
    secret = next(item for item in identity["items"] if item["key"] == "JWT_SECRET_KEY")
    assert issuer["value"] == "https://login.example.local/realms/eaap"
    assert secret["value"] == "configured"


def test_update_section_settings_rejects_unknown_keys(monkeypatch, tmp_path):
    monkeypatch.setattr(settings_router, "CONFIG_PATH", tmp_path / "runtime-config.json")

    app = FastAPI()
    app.include_router(router, prefix="/v1/settings")

    response = TestClient(app).put(
        "/v1/settings/sections/rbac",
        json={"values": {"UNSUPPORTED_KEY": "value"}},
    )

    assert response.status_code == 400
