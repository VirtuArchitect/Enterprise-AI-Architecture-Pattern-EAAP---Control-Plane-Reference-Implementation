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
