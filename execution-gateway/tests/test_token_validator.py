"""Tests for the EAAP Execution Gateway Token Validator.

Validates GR-007 (deny by default), GR-009 (rollback plan), and all
token admission checks.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_gateway.token_validator import TokenValidationError, TokenValidator
from eaap_shared.enums import BlastRadius, DomainType, ExecutionState
from eaap_shared.models import ExecutionToken


def make_valid_token(**kwargs) -> ExecutionToken:
    defaults = dict(
        correlation_id="test-correlation-001",
        tenant_id="tenant-test-001",
        authorized_actor="operator@enterprise.com",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        state=ExecutionState.APPROVED,
        approved_by=["approver@enterprise.com"],
        required_approvers=1,
        allowed_actions=["read", "validate"],
        target_domain=DomainType.NUTANIX,
        target_resources=["cluster-01"],
        blast_radius=BlastRadius.LOCAL,
        rollback_plan_id="rollback-plan-001",
    )
    defaults.update(kwargs)
    return ExecutionToken(**defaults)


class TestTokenValidator:
    def setup_method(self):
        self.validator = TokenValidator()

    def test_valid_token_passes(self):
        token = make_valid_token()
        # Should not raise
        self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")

    def test_authorized_actor_mismatch_blocked(self):
        token = make_valid_token(authorized_actor="operator@enterprise.com")
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "intruder@enterprise.com", "read")
        assert exc_info.value.code == "ACTOR_NOT_AUTHORIZED"
        assert exc_info.value.governing_rule.value == "GR-007"

    def test_request_tenant_scope_mismatch_blocked(self):
        token = make_valid_token(tenant_id="tenant-a")
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(
                token,
                "operator@enterprise.com",
                "read",
                tenant_id="tenant-b",
            )
        assert exc_info.value.code == "TENANT_SCOPE_MISMATCH"
        assert exc_info.value.governing_rule.value == "GR-007"

    def test_expired_token_blocked(self):
        token = make_valid_token(expires_at=datetime.now(timezone.utc) - timedelta(hours=1))
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "TOKEN_WINDOW_EXPIRED"

    def test_revoked_token_blocked(self):
        token = make_valid_token(
            state=ExecutionState.REVOKED,
            revocation_reason="Emergency revocation",
        )
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "TOKEN_REVOKED"

    def test_action_not_in_allowlist_blocked(self):
        """GR-007: deny by default - action not in allowlist is blocked."""
        token = make_valid_token(allowed_actions=["read"])
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "write", "tenant-test-001")
        assert exc_info.value.code == "ACTION_NOT_ALLOWED"
        assert exc_info.value.governing_rule.value == "GR-007"

    def test_empty_allowlist_blocked(self):
        """GR-007: empty allowlist denies all actions."""
        token = make_valid_token(allowed_actions=[])
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "EMPTY_ALLOWLIST"

    def test_no_rollback_plan_blocked(self):
        """GR-009: no rollback plan reference blocks execution."""
        token = make_valid_token(rollback_plan_id="")
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "NO_ROLLBACK_PLAN"
        assert exc_info.value.governing_rule.value == "GR-009"

    def test_insufficient_approvals_blocked(self):
        """GR-004: insufficient approvers blocks execution."""
        token = make_valid_token(
            approved_by=[],
            required_approvers=2,
        )
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "INSUFFICIENT_APPROVALS"

    def test_pending_token_blocked(self):
        token = make_valid_token(state=ExecutionState.PENDING)
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "TOKEN_NOT_APPROVED"

    def test_completed_token_idempotency_blocked(self):
        token = make_valid_token(state=ExecutionState.COMPLETED)
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "TOKEN_CONSUMED"

    def test_actor_scope_mismatch_blocked(self):
        token = make_valid_token()
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "other@enterprise.com", "read", "tenant-test-001")
        assert exc_info.value.code == "ACTOR_SCOPE_MISMATCH"

    def test_tenant_scope_mismatch_blocked(self):
        token = make_valid_token()
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(token, "operator@enterprise.com", "read", "tenant-other")
        assert exc_info.value.code == "TENANT_SCOPE_MISMATCH"

    def test_resource_scope_mismatch_blocked(self):
        token = make_valid_token()
        with pytest.raises(TokenValidationError) as exc_info:
            self.validator.validate(
                token,
                "operator@enterprise.com",
                "read",
                "tenant-test-001",
                ["cluster-02"],
            )
        assert exc_info.value.code == "RESOURCE_NOT_ALLOWED"
