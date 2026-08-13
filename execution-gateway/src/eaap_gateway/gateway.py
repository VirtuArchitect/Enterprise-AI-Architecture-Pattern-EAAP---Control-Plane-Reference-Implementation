"""EAAP Automation Gateway - sole execution interface per GR-007."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from eaap_shared.audit import build_audit_event
from eaap_shared.connectors import (
    ConnectorActionContract,
    ConnectorContract,
    load_connector_contracts,
)
from eaap_shared.enums import AuditEventType, ExecutionState, GoverningRule
from eaap_shared.logging import get_logger
from eaap_shared.models import AuditEvent, ExecutionToken, RollbackPlan

from .token_validator import TokenValidationError, TokenValidator

logger = get_logger(__name__)


class ExecutionRequest:
    """A validated execution request entering the gateway."""

    def __init__(
        self,
        token: ExecutionToken,
        action: str,
        parameters: Dict[str, Any],
        requesting_actor: str,
        tenant_id: str,
        idempotency_key: Optional[str] = None,
    ) -> None:
        self.token = token
        self.action = action
        self.parameters = parameters
        self.requesting_actor = requesting_actor
        self.tenant_id = tenant_id
        self.idempotency_key = idempotency_key or token.idempotency_key


class ExecutionResult:
    """Result of a gateway execution."""

    def __init__(
        self,
        success: bool,
        token_id: str,
        action: str,
        output: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
        audit_events: Optional[List[AuditEvent]] = None,
    ) -> None:
        self.success = success
        self.token_id = token_id
        self.action = action
        self.output = output or {}
        self.error = error
        self.audit_events = audit_events or []
        self.executed_at = datetime.now(timezone.utc)


class AutomationGateway:
    """Automation gateway between governed approvals and connector execution."""

    def __init__(
        self,
        connector_registry: Optional[Any] = None,
        audit_service: Optional[Any] = None,
        attempt_repository: Optional[Any] = None,
        token_repository: Optional[Any] = None,
    ) -> None:
        self._validator = TokenValidator()
        self._connectors = connector_registry
        self._audit = audit_service
        self._attempts = attempt_repository
        self._tokens = token_repository
        self._consumed_idempotency_keys: set[str] = set()
        self._connector_contracts: dict[Any, ConnectorContract] = self._load_contracts()

    def _load_contracts(self) -> dict[Any, ConnectorContract]:
        path = os.getenv("EAAP_CONNECTOR_CONTRACT_FILE", "").strip()
        if not path:
            return {}
        try:
            return dict(load_connector_contracts(path))
        except FileNotFoundError:
            logger.warning("Connector contract file not found", path=path)
            return {}
        except Exception as exc:
            logger.warning("Connector contract file could not be loaded", path=path, error=str(exc))
            return {}

    async def execute(
        self,
        request: ExecutionRequest,
        rollback_plan: Optional[RollbackPlan] = None,
    ) -> ExecutionResult:
        """Execute an action after token, scope, rollback, and idempotency checks."""
        audit_events: List[AuditEvent] = []
        token = request.token

        start_event = build_audit_event(
            event_type=AuditEventType.EXECUTION_STARTED,
            correlation_id=token.correlation_id,
            actor=request.requesting_actor,
            tenant_id=request.tenant_id,
            payload={
                "token_id": token.token_id,
                "action": request.action,
                "domain": token.target_domain.value,
                "blast_radius": token.blast_radius.value,
                "idempotency_key": request.idempotency_key,
            },
            domain=token.target_domain,
        )
        audit_events.append(start_event)
        await self._write_audit(start_event)

        try:
            if self._attempts:
                existing_attempt = await self._attempts.get_existing_attempt(request.idempotency_key)
                if existing_attempt:
                    return ExecutionResult(
                        success=True,
                        token_id=token.token_id,
                        action=request.action,
                        output=existing_attempt,
                        audit_events=audit_events,
                    )

            self._validator.validate(
                token,
                request.requesting_actor,
                request.action,
                tenant_id=request.tenant_id,
                target_resources=self._target_resources_from_parameters(request.parameters),
            )

            if self._attempts:
                await self._attempts.begin_attempt(
                    request.idempotency_key,
                    token.token_id,
                    request.action,
                    request.tenant_id,
                    request.requesting_actor,
                )
            if self._tokens:
                await self._tokens.update_state(
                    token.token_id,
                    ExecutionState.ACTIVE,
                    request.requesting_actor,
                )

            if request.idempotency_key in self._consumed_idempotency_keys:
                return ExecutionResult(
                    success=True,
                    token_id=token.token_id,
                    action=request.action,
                    output={"idempotency": "DUPLICATE_REQUEST_SUPPRESSED"},
                    audit_events=audit_events,
                )

            if rollback_plan is None and token.rollback_plan_id:
                raise TokenValidationError(
                    "ROLLBACK_PLAN_REQUIRED",
                    f"Token '{token.token_id}' references rollback plan "
                    f"'{token.rollback_plan_id}' but no rollback plan was provided.",
                    GoverningRule.GR_009,
                )

            action_contract = self._action_contract(request)
            if action_contract.mutating and action_contract.rollback_required and not token.rollback_plan_id:
                raise ValueError(
                    f"Mutating action '{request.action}' requires a rollback plan reference."
                )

            output = await self._route_to_connector(request)
            self._consumed_idempotency_keys.add(request.idempotency_key)

            complete_event = build_audit_event(
                event_type=AuditEventType.EXECUTION_COMPLETED,
                correlation_id=token.correlation_id,
                actor=request.requesting_actor,
                tenant_id=request.tenant_id,
                payload={
                    "token_id": token.token_id,
                    "action": request.action,
                    "output": output,
                },
                domain=token.target_domain,
            )
            audit_events.append(complete_event)
            await self._write_audit(complete_event)

            if self._attempts:
                await self._attempts.complete_attempt(request.idempotency_key, output)
            if self._tokens:
                await self._tokens.update_state(
                    token.token_id,
                    ExecutionState.COMPLETED,
                    request.requesting_actor,
                )

            logger.info(
                "Gateway execution completed",
                token_id=token.token_id,
                action=request.action,
                domain=token.target_domain.value,
            )

            return ExecutionResult(
                success=True,
                token_id=token.token_id,
                action=request.action,
                output=output,
                audit_events=audit_events,
            )

        except TokenValidationError as exc:
            fail_event = build_audit_event(
                event_type=AuditEventType.EXECUTION_FAILED,
                correlation_id=token.correlation_id,
                actor=request.requesting_actor,
                tenant_id=request.tenant_id,
                payload={
                    "token_id": token.token_id,
                    "action": request.action,
                    "error_code": exc.code,
                    "error_message": exc.message,
                    "governing_rule": exc.governing_rule.value if exc.governing_rule else None,
                },
                domain=token.target_domain,
            )
            audit_events.append(fail_event)
            await self._write_audit(fail_event)
            if self._attempts:
                await self._attempts.fail_attempt(request.idempotency_key, exc.message)
            raise

        except Exception as exc:
            fail_event = build_audit_event(
                event_type=AuditEventType.EXECUTION_FAILED,
                correlation_id=token.correlation_id,
                actor=request.requesting_actor,
                tenant_id=request.tenant_id,
                payload={
                    "token_id": token.token_id,
                    "action": request.action,
                    "error": str(exc),
                },
                domain=token.target_domain,
            )
            audit_events.append(fail_event)
            await self._write_audit(fail_event)
            if self._attempts:
                await self._attempts.fail_attempt(request.idempotency_key, str(exc))
            logger.error("Gateway execution failed", exc_info=exc, token_id=token.token_id)
            raise

    async def _route_to_connector(self, request: ExecutionRequest) -> Dict[str, Any]:
        """Route to infrastructure connector per domain."""
        if self._connectors:
            connector = self._connectors.get(request.token.target_domain)
            if connector:
                return await connector.execute(request.action, request.parameters)

        logger.info(
            "Gateway stub execution",
            domain=request.token.target_domain.value,
            action=request.action,
        )
        action_contract = self._action_contract(request)
        return {
            "status": "STUB_EXECUTED",
            "domain": request.token.target_domain.value,
            "action": request.action,
            "execution_mode": "DRY_RUN" if request.parameters.get("dry_run") else "CONTROLLED",
            "read_only": action_contract.read_only,
            "mutating": action_contract.mutating,
            "note": "Connector contract enforced; vendor adapter not configured.",
        }

    def _action_contract(self, request: ExecutionRequest) -> ConnectorActionContract:
        contract = self._connector_contracts.get(request.token.target_domain)
        if contract:
            return contract.classify_action(request.action)
        action = request.action.strip().lower()
        read_only = action in {"read", "validate", "report", "dry_run", "plan"}
        mutating = not read_only
        return ConnectorActionContract(
            name=request.action,
            description="Default gateway action contract",
            read_only=read_only,
            mutating=mutating,
            rollback_required=mutating,
            evidence_required=True,
        )

    def _target_resources_from_parameters(self, parameters: Dict[str, Any]) -> List[str]:
        resources: List[str] = []
        for key in ("target_resource", "resource_id", "resource"):
            value = parameters.get(key)
            if isinstance(value, str):
                resources.append(value)
            elif isinstance(value, list):
                resources.extend(item for item in value if isinstance(item, str))
        return resources

    async def _write_audit(self, event: AuditEvent) -> None:
        if self._audit:
            await self._audit.write(event)
        else:
            logger.info(
                "Audit event",
                event_type=event.event_type.value,
                event_id=event.event_id,
            )
