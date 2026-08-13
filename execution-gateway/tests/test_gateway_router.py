"""Route-level tests for gateway token admission boundaries."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_gateway.routers import gateway_router  # noqa: E402
from eaap_shared.enums import BlastRadius, DomainType, ExecutionState  # noqa: E402
from eaap_shared.models import ExecutionToken  # noqa: E402


def make_token(**kwargs) -> ExecutionToken:
    defaults = dict(
        correlation_id="test-correlation-gateway",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        state=ExecutionState.APPROVED,
        approved_by=["approver@enterprise.com"],
        required_approvers=1,
        authorized_actor="operator@enterprise.com",
        tenant_id="tenant-default",
        allowed_actions=["read"],
        target_domain=DomainType.NUTANIX,
        blast_radius=BlastRadius.LOCAL,
        rollback_plan_id="rollback-plan-001",
    )
    defaults.update(kwargs)
    return ExecutionToken(**defaults)


class FakeTokenRepository:
    def __init__(self, token: ExecutionToken | None):
        self.token = token
        self.claimed = False
        self.completed = False

    async def get_token(self, token_id: str) -> ExecutionToken | None:
        return self.token

    async def claim_for_execution(self, token_id: str) -> ExecutionToken | None:
        if self.token is None or self.token.state != ExecutionState.APPROVED:
            return None
        self.claimed = True
        self.token = self.token.model_copy(update={"state": ExecutionState.ACTIVE})
        return self.token

    async def update_state(
        self,
        token_id: str,
        state: ExecutionState,
        actor: str,
        reason: str | None = None,
    ) -> None:
        self.completed = state == ExecutionState.COMPLETED


class FakeAuditRepository:
    events = []

    def __init__(self, session):
        self.session = session

    async def append(self, event):
        self.events.append(event)
        return event


async def fake_session():
    yield object()


def client_with_repo(monkeypatch, repo: FakeTokenRepository) -> TestClient:
    monkeypatch.setenv("EAAP_RBAC_MODE", "advisory")
    monkeypatch.setenv("EAAP_RBAC_DEFAULT_ROLE", "gateway-executor")
    monkeypatch.setenv("EAAP_RBAC_DEFAULT_USER", "operator@enterprise.com")
    app = FastAPI()
    app.include_router(gateway_router.router, prefix="/v1/gateway")
    app.dependency_overrides[gateway_router.get_session_dep] = fake_session
    monkeypatch.setattr(gateway_router, "TokenRepository", lambda session: repo)
    FakeAuditRepository.events = []
    monkeypatch.setattr(gateway_router, "AuditEventRepository", FakeAuditRepository)
    return TestClient(app)


def enforcing_client_with_repo(monkeypatch, repo: FakeTokenRepository) -> TestClient:
    monkeypatch.setenv("EAAP_RBAC_MODE", "enforcing")
    monkeypatch.setenv("AUTH_TRUSTED_PROXY_HEADERS", "true")
    app = FastAPI()
    app.include_router(gateway_router.router, prefix="/v1/gateway")
    app.dependency_overrides[gateway_router.get_session_dep] = fake_session
    monkeypatch.setattr(gateway_router, "TokenRepository", lambda session: repo)
    FakeAuditRepository.events = []
    monkeypatch.setattr(gateway_router, "AuditEventRepository", FakeAuditRepository)
    return TestClient(app)


def test_gateway_requires_token_id_not_client_supplied_token(monkeypatch):
    repo = FakeTokenRepository(make_token())
    client = client_with_repo(monkeypatch, repo)

    response = client.post(
        "/v1/gateway/execute",
        json={
            "token": make_token().model_dump(mode="json"),
            "action": "read",
            "requesting_actor": "operator@enterprise.com",
            "tenant_id": "tenant-default",
        },
    )

    assert response.status_code == 422
    assert not repo.claimed


def test_gateway_loads_and_consumes_persisted_token(monkeypatch):
    repo = FakeTokenRepository(make_token())
    client = client_with_repo(monkeypatch, repo)

    response = client.post(
        "/v1/gateway/execute",
        json={
            "token_id": repo.token.token_id,
            "action": "read",
            "requesting_actor": "operator@enterprise.com",
            "tenant_id": "tenant-default",
        },
    )

    assert response.status_code == 200
    assert repo.claimed
    assert repo.completed
    assert [event.event_type.value for event in FakeAuditRepository.events] == [
        "EXECUTION_STARTED",
        "EXECUTION_COMPLETED",
    ]


def test_gateway_does_not_claim_token_that_fails_scope_validation(monkeypatch):
    repo = FakeTokenRepository(make_token(authorized_actor="other@enterprise.com"))
    client = client_with_repo(monkeypatch, repo)

    response = client.post(
        "/v1/gateway/execute",
        json={
            "token_id": repo.token.token_id,
            "action": "read",
            "requesting_actor": "operator@enterprise.com",
            "tenant_id": "tenant-default",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "ACTOR_NOT_AUTHORIZED"
    assert not repo.claimed


def test_gateway_enforcing_blocks_cross_tenant_execution(monkeypatch):
    repo = FakeTokenRepository(make_token())
    client = enforcing_client_with_repo(monkeypatch, repo)

    response = client.post(
        "/v1/gateway/execute",
        headers={
            "x-eaap-user": "operator@enterprise.com",
            "x-eaap-tenant": "tenant-default",
            "x-eaap-roles": "gateway-executor",
        },
        json={
            "token_id": repo.token.token_id,
            "action": "read",
            "requesting_actor": "operator@enterprise.com",
            "tenant_id": "tenant-other",
        },
    )

    assert response.status_code == 403
    assert not repo.claimed


def test_gateway_enforcing_ignores_client_actor_spoof(monkeypatch):
    repo = FakeTokenRepository(make_token())
    client = enforcing_client_with_repo(monkeypatch, repo)

    response = client.post(
        "/v1/gateway/execute",
        headers={
            "x-eaap-user": "operator@enterprise.com",
            "x-eaap-tenant": "tenant-default",
            "x-eaap-roles": "gateway-executor",
        },
        json={
            "token_id": repo.token.token_id,
            "action": "read",
            "requesting_actor": "attacker@enterprise.com",
            "tenant_id": "tenant-default",
        },
    )

    assert response.status_code == 200
    assert repo.claimed
    assert repo.completed


def test_gateway_reports_connector_contract_metadata(monkeypatch):
    repo = FakeTokenRepository(make_token(allowed_actions=["execute"]))
    client = client_with_repo(monkeypatch, repo)

    response = client.post(
        "/v1/gateway/execute",
        json={
            "token_id": repo.token.token_id,
            "action": "execute",
            "parameters": {"dry_run": True},
            "requesting_actor": "operator@enterprise.com",
            "tenant_id": "tenant-default",
        },
    )

    assert response.status_code == 200
    assert response.json()["output"]["execution_mode"] == "DRY_RUN"
    assert response.json()["output"]["mutating"] is True
