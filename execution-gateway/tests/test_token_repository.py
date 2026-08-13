"""Regression tests for persisted execution token parsing."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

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
