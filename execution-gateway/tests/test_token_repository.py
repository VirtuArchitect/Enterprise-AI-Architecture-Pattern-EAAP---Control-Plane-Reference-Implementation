"""Regression tests for persisted execution token parsing."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))

from eaap_shared.db.repositories.token_repository import TokenRepository  # noqa: E402
from eaap_shared.enums import BlastRadius, DomainType, ExecutionState  # noqa: E402
from eaap_shared.models import ExecutionToken  # noqa: E402


class PersistedTokenRow:
    def __init__(self, full_token: str | dict) -> None:
        self._mapping = {
            "full_token": full_token,
            "state": ExecutionState.REVOKED.value,
            "revocation_reason": "operator-cancelled",
            "revoked_at": datetime.now(timezone.utc),
        }


class RecordingSession:
    def __init__(self) -> None:
        self.statements: list[object] = []
        self.params: list[dict[str, object]] = []
        self.commits = 0

    async def execute(self, statement: object, params: dict[str, object]) -> None:
        self.statements.append(statement)
        self.params.append(params)

    async def commit(self) -> None:
        self.commits += 1


def make_token() -> ExecutionToken:
    return ExecutionToken(
        correlation_id="corr-jsonb-token",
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


@pytest.mark.asyncio
async def test_save_token_persists_required_postgres_columns() -> None:
    token = make_token().model_copy(
        update={
            "issued_for_approval_id": "approval-001",
            "revocation_reason": "pre-seeded-test",
            "revoked_at": datetime.now(timezone.utc),
        }
    )
    session = RecordingSession()
    repository = TokenRepository(session=session)

    await repository.save_token(token)

    assert session.commits == 1
    statement = str(session.statements[0])
    params = session.params[0]
    assert "tenant_id" in statement
    assert "authorized_actor" in statement
    assert "issued_for_approval_id" in statement
    assert params["tenant_id"] == "tenant-default"
    assert params["authorized_actor"] == "operator@enterprise.com"
    assert params["issued_for_approval_id"] == "approval-001"
    assert params["revocation_reason"] == "pre-seeded-test"
    assert params["revoked_at"] == token.revoked_at


@pytest.mark.asyncio
async def test_save_token_rejects_missing_tenant_scope() -> None:
    token = make_token().model_copy(update={"tenant_id": None})
    session = RecordingSession()
    repository = TokenRepository(session=session)

    with pytest.raises(ValueError, match="tenant_id"):
        await repository.save_token(token)

    assert session.statements == []
    assert session.commits == 0


@pytest.mark.asyncio
async def test_save_token_rejects_missing_authorized_actor() -> None:
    token = make_token().model_copy(update={"authorized_actor": None})
    session = RecordingSession()
    repository = TokenRepository(session=session)

    with pytest.raises(ValueError, match="authorized_actor"):
        await repository.save_token(token)

    assert session.statements == []
    assert session.commits == 0


def test_token_repository_accepts_jsonb_dict_payload() -> None:
    token = make_token()
    repository = TokenRepository(session=object())

    parsed = repository._token_from_row(
        PersistedTokenRow(token.model_dump(mode="json")),
    )

    assert parsed.token_id == token.token_id
    assert parsed.state == ExecutionState.REVOKED
    assert parsed.revocation_reason == "operator-cancelled"


def test_token_repository_accepts_json_string_payload() -> None:
    token = make_token()
    repository = TokenRepository(session=object())

    parsed = repository._token_from_row(PersistedTokenRow(token.model_dump_json()))

    assert parsed.token_id == token.token_id
    assert parsed.state == ExecutionState.REVOKED
