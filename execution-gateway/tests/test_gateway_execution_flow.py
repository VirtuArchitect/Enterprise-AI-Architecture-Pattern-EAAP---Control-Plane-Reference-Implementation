"""Integration-style tests for gateway admission and audit behaviour."""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "shared" / "src"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from eaap_gateway.gateway import AutomationGateway, ExecutionRequest
from eaap_gateway.token_validator import TokenValidationError
from eaap_shared.audit import verify_chain
from eaap_shared.enums import BlastRadius, DomainType, ExecutionState
from eaap_shared.models import AuditEvent, ExecutionToken, RollbackPlan


class MemoryAudit:
    def __init__(self) -> None:
        self.events: list[AuditEvent] = []

    async def write(self, event: AuditEvent) -> None:
        from eaap_shared.audit import seal_event

        previous = self.events[-1].event_hash if self.events else None
        self.events.append(seal_event(event, previous))


class MemoryAttempts:
    def __init__(self) -> None:
        self.results: dict[str, dict] = {}

    async def get_existing_attempt(self, key: str):
        return self.results.get(key)

    async def begin_attempt(self, key: str, token_id: str, action: str, tenant_id: str, actor: str):
        if key in self.results:
            return self.results[key]
        self.results[key] = {
            "status": "STARTED",
            "token_id": token_id,
            "action": action,
            "tenant_id": tenant_id,
            "actor": actor,
        }
        return None

    async def complete_attempt(self, key: str, result: dict) -> None:
        self.results[key] = {
            "status": "DUPLICATE_REQUEST_SUPPRESSED",
            "state": "COMPLETED",
            "result": result,
            "error": None,
        }

    async def fail_attempt(self, key: str, error: str) -> None:
        self.results[key] = {
            "status": "DUPLICATE_REQUEST_SUPPRESSED",
            "state": "FAILED",
            "result": None,
            "error": error,
        }


class MemoryTokens:
    def __init__(self) -> None:
        self.states: list[ExecutionState] = []

    async def update_state(
        self,
        token_id: str,
        state: ExecutionState,
        actor: str,
        reason: str | None = None,
    ) -> None:
        self.states.append(state)


def make_token() -> ExecutionToken:
    return ExecutionToken(
        correlation_id="test-correlation-001",
        tenant_id="tenant-test-001",
        authorized_actor="operator@enterprise.com",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        state=ExecutionState.APPROVED,
        approved_by=["approver@enterprise.com"],
        required_approvers=1,
        allowed_actions=["validate"],
        target_domain=DomainType.NUTANIX,
        target_resources=["cluster-01"],
        blast_radius=BlastRadius.LOCAL,
        rollback_plan_id="rollback-plan-001",
    )


def make_rollback_plan() -> RollbackPlan:
    return RollbackPlan(
        plan_id="rollback-plan-001",
        correlation_id="test-correlation-001",
        created_by="operator@enterprise.com",
        target_domain=DomainType.NUTANIX,
        target_resources=["cluster-01"],
        rollback_steps=["restore previous cluster configuration"],
    )


@pytest.mark.asyncio
async def test_gateway_blocks_missing_rollback_plan() -> None:
    audit = MemoryAudit()
    gateway = AutomationGateway(audit_service=audit)
    request = ExecutionRequest(
        token=make_token(),
        action="validate",
        parameters={"target_resource": "cluster-01"},
        requesting_actor="operator@enterprise.com",
        tenant_id="tenant-test-001",
    )

    with pytest.raises(TokenValidationError) as exc_info:
        await gateway.execute(request, rollback_plan=None)

    assert exc_info.value.code == "ROLLBACK_PLAN_REQUIRED"
    assert [event.event_type.value for event in audit.events] == [
        "EXECUTION_STARTED",
        "EXECUTION_FAILED",
    ]
    assert verify_chain(audit.events) == []


@pytest.mark.asyncio
async def test_gateway_executes_matching_token_and_rollback_plan() -> None:
    audit = MemoryAudit()
    gateway = AutomationGateway(audit_service=audit)
    request = ExecutionRequest(
        token=make_token(),
        action="validate",
        parameters={"target_resource": "cluster-01"},
        requesting_actor="operator@enterprise.com",
        tenant_id="tenant-test-001",
    )

    result = await gateway.execute(request, rollback_plan=make_rollback_plan())

    assert result.success is True
    assert result.output["status"] == "STUB_EXECUTED"
    assert [event.event_type.value for event in audit.events] == [
        "EXECUTION_STARTED",
        "EXECUTION_COMPLETED",
    ]
    assert verify_chain(audit.events) == []


@pytest.mark.asyncio
async def test_gateway_records_token_state_and_durable_idempotency() -> None:
    audit = MemoryAudit()
    attempts = MemoryAttempts()
    tokens = MemoryTokens()
    gateway = AutomationGateway(
        audit_service=audit,
        attempt_repository=attempts,
        token_repository=tokens,
    )
    token = make_token()
    request = ExecutionRequest(
        token=token,
        action="validate",
        parameters={"target_resource": "cluster-01"},
        requesting_actor="operator@enterprise.com",
        tenant_id="tenant-test-001",
    )

    first = await gateway.execute(request, rollback_plan=make_rollback_plan())
    replay_token = token.model_copy(update={"state": ExecutionState.COMPLETED})
    replay = await gateway.execute(
        ExecutionRequest(
            token=replay_token,
            action="validate",
            parameters={"target_resource": "cluster-01"},
            requesting_actor="operator@enterprise.com",
            tenant_id="tenant-test-001",
            idempotency_key=request.idempotency_key,
        ),
        rollback_plan=make_rollback_plan(),
    )

    assert first.success is True
    assert replay.success is True
    assert replay.output["state"] == "COMPLETED"
    assert tokens.states == [ExecutionState.ACTIVE, ExecutionState.COMPLETED]
