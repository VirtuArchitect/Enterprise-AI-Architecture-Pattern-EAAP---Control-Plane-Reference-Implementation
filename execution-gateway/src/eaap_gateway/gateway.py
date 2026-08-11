"""EAAP Automation Gateway - Sole execution interface per GR-007.

The AI layer never directly touches infrastructure. Every infrastructure action
must pass through this gateway with a valid, approved, time-bound execution token.

Execution lifecycle: PLAN → APPROVE → EXECUTE → AUDIT
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from eaap_shared.audit import build_audit_event
from eaap_shared.enums import AuditEventType, ExecutionState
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
    """The EAAP Automation Gateway.

    Sole permitted execution interface between the AI governance layer
    and infrastructure connectors. Enforces deny-by-default, RBAC,
    token validation, idempotency, and immutable audit logging.

    Phase 1: Validates tokens and stubs execution calls.
    Phase 2: Routes to infrastructure connector framework.
    """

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

    async def execute(
        self,
        request: ExecutionRequest,
        rollback_plan: Optional[RollbackPlan] = None,
    ) -> ExecutionResult:
        """Execute an action through the gateway after full validation.

        Raises TokenValidationError if any admission check fails.
        All executions are audit logged regardless of outcome.
        """
        audit_events: List[AuditEvent] = []
        token = request.token

        # ── Pre-execution audit ──────────────────────────────────────────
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
            duplicate = await self._check_idempotency(request, token, audit_events)
            if duplicate is not None:
                return duplicate

            # ── Token validation (all checks must pass) ──────────────────
            self._validator.validate(
                token,
                request.requesting_actor,
                request.action,
                request.tenant_id,
                self._requested_resources(request),
            )

            # ── Idempotency check ────────────────────────────────────────
            if self._attempts:
                duplicate = await self._attempts.begin_attempt(
                    request.idempotency_key,
                    token.token_id,
                    request.action,
                    request.tenant_id,
                    request.requesting_actor,
                )
                if duplicate is not None:
                    logger.warning(
                        "Idempotency key already recorded - returning durable cached result",
                        idempotency_key=request.idempotency_key,
                        token_id=token.token_id,
                    )
                    return ExecutionResult(
                        success=True,
                        token_id=token.token_id,
                        action=request.action,
                        output=duplicate,
                        audit_events=audit_events,
                    )
            elif request.idempotency_key in self._consumed_idempotency_keys:
                logger.warning(
                    "Idempotency key already consumed - returning cached result",
                    idempotency_key=request.idempotency_key,
                    token_id=token.token_id,
                )
                return ExecutionResult(
                    success=True,
                    token_id=token.token_id,
                    action=request.action,
                    output={"idempotency": "DUPLICATE_REQUEST_SUPPRESSED"},
                    audit_events=audit_events,
                )

            # ── Rollback plan verification (GR-009) ──────────────────────
            self._validate_rollback_plan(token, rollback_plan, request)
            if self._tokens:
                await self._tokens.update_state(
                    token.token_id,
                    ExecutionState.ACTIVE,
                    request.requesting_actor,
                )

            # ── Route to connector (Phase 1: stub) ──────────────────────
            output = await self._route_to_connector(request)

            # ── Mark idempotency key consumed ────────────────────────────
            if self._attempts:
                await self._attempts.complete_attempt(request.idempotency_key, output)
            else:
                self._consumed_idempotency_keys.add(request.idempotency_key)
            if self._tokens:
                await self._tokens.update_state(
                    token.token_id,
                    ExecutionState.COMPLETED,
                    request.requesting_actor,
                )

            # ── Post-execution audit ─────────────────────────────────────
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

    async def _route_to_connector(
        self, request: ExecutionRequest
    ) -> Dict[str, Any]:
        """Route to infrastructure connector per domain.

        Phase 1: Returns stub output.
        Phase 2: Routes to registered connector for the target domain.
        """
        if self._connectors:
            connector = self._connectors.get(request.token.target_domain)
            if connector:
                return await connector.execute(request.action, request.parameters)

        # Phase 1 stub
        logger.info(
            "Gateway stub execution",
            domain=request.token.target_domain.value,
            action=request.action,
        )
        return {
            "status": "STUB_EXECUTED",
            "domain": request.token.target_domain.value,
            "action": request.action,
            "note": "Phase 1 stub. Real connector registered in Phase 2.",
        }

    async def _check_idempotency(
        self,
        request: ExecutionRequest,
        token: ExecutionToken,
        audit_events: List[AuditEvent],
    ) -> Optional[ExecutionResult]:
        if self._attempts:
            duplicate = await self._attempts.get_existing_attempt(request.idempotency_key)
            if duplicate is not None:
                logger.warning(
                    "Idempotency key already recorded - returning durable cached result",
                    idempotency_key=request.idempotency_key,
                    token_id=token.token_id,
                )
                return ExecutionResult(
                    success=True,
                    token_id=token.token_id,
                    action=request.action,
                    output=duplicate,
                    audit_events=audit_events,
                )
        elif request.idempotency_key in self._consumed_idempotency_keys:
            logger.warning(
                "Idempotency key already consumed - returning cached result",
                idempotency_key=request.idempotency_key,
                token_id=token.token_id,
            )
            return ExecutionResult(
                success=True,
                token_id=token.token_id,
                action=request.action,
                output={"idempotency": "DUPLICATE_REQUEST_SUPPRESSED"},
                audit_events=audit_events,
            )
        return None

    async def _write_audit(self, event: AuditEvent) -> None:
        if self._audit:
            await self._audit.write(event)
        else:
            logger.info(
                "Audit event",
                event_type=event.event_type.value,
                event_id=event.event_id,
            )

    def _requested_resources(self, request: ExecutionRequest) -> List[str]:
        resources = request.parameters.get("target_resources")
        if resources is None:
            resource = request.parameters.get("target_resource")
            return [str(resource)] if resource else []
        if isinstance(resources, list):
            return [str(resource) for resource in resources]
        return [str(resources)]

    def _validate_rollback_plan(
        self,
        token: ExecutionToken,
        rollback_plan: Optional[RollbackPlan],
        request: ExecutionRequest,
    ) -> None:
        if rollback_plan is None:
            raise TokenValidationError(
                "ROLLBACK_PLAN_REQUIRED",
                "Token references a rollback plan, but no rollback_plan was supplied to the gateway.",
                None,
            )

        if rollback_plan.plan_id != token.rollback_plan_id:
            raise TokenValidationError(
                "ROLLBACK_PLAN_MISMATCH",
                "Supplied rollback plan does not match token.rollback_plan_id.",
                None,
            )
        if rollback_plan.correlation_id != token.correlation_id:
            raise TokenValidationError(
                "ROLLBACK_CORRELATION_MISMATCH",
                "Rollback plan correlation_id does not match execution token.",
                None,
            )
        if rollback_plan.target_domain != token.target_domain:
            raise TokenValidationError(
                "ROLLBACK_DOMAIN_MISMATCH",
                "Rollback plan target_domain does not match execution token.",
                None,
            )
        if not rollback_plan.rollback_steps:
            raise TokenValidationError(
                "ROLLBACK_STEPS_EMPTY",
                "Rollback plan has no rollback_steps. Execution blocked per GR-009.",
                None,
            )

        requested_resources = self._requested_resources(request)
        resources_to_check = requested_resources or rollback_plan.target_resources
        token_resources = set(token.target_resources)
        plan_resources = set(rollback_plan.target_resources)
        if token_resources and not set(resources_to_check).issubset(token_resources):
            raise TokenValidationError(
                "ROLLBACK_RESOURCE_TOKEN_SCOPE_MISMATCH",
                "Rollback resources are outside the execution token resource scope.",
                None,
            )
        if plan_resources and requested_resources and not set(requested_resources).issubset(plan_resources):
            raise TokenValidationError(
                "ROLLBACK_RESOURCE_PLAN_SCOPE_MISMATCH",
                "Requested resources are outside the supplied rollback plan scope.",
                None,
            )
