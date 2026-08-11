"""Execution Token Validator - Enforces all pre-execution checks before gateway admission.

Pre-execution gate enforces:
  - Token validity (not expired, not revoked)
  - RBAC: requesting actor matches token scope
  - Action allowlist: requested action is in token.allowed_actions (deny by default)
  - Idempotency: token has not already been consumed
  - Rollback plan presence (GR-009)
  - Time-bound execution window
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from eaap_shared.enums import ExecutionState, GoverningRule
from eaap_shared.logging import get_logger
from eaap_shared.models import ExecutionToken

logger = get_logger(__name__)


class TokenValidationError(Exception):
    """Raised when token validation fails - blocks execution."""

    def __init__(self, code: str, message: str, rule: Optional[GoverningRule] = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.governing_rule = rule


class TokenValidator:
    """Validates execution tokens against all gateway admission criteria."""

    def validate(
        self,
        token: ExecutionToken,
        requesting_actor: str,
        requested_action: str,
        tenant_id: str,
        target_resources: Optional[List[str]] = None,
    ) -> None:
        """Validate a token for a specific actor and action.

        Raises TokenValidationError if any check fails.
        All checks must pass for execution to be admitted.
        """
        errors: List[Tuple[str, str, Optional[GoverningRule]]] = []

        now = datetime.now(timezone.utc)

        # Tenant and actor scope checks
        if token.tenant_id != tenant_id:
            errors.append(
                (
                    "TENANT_SCOPE_MISMATCH",
                    f"Token tenant '{token.tenant_id}' does not match request tenant '{tenant_id}'.",
                    GoverningRule.GR_007,
                )
            )

        if token.authorized_actor != requesting_actor:
            errors.append(
                (
                    "ACTOR_SCOPE_MISMATCH",
                    f"Token is authorized for '{token.authorized_actor}', not '{requesting_actor}'.",
                    GoverningRule.GR_007,
                )
            )

        # ── State checks ──────────────────────────────────────────────────
        if token.state == ExecutionState.EXPIRED:
            errors.append(("TOKEN_EXPIRED", f"Token '{token.token_id}' has expired.", None))
        elif token.state == ExecutionState.REVOKED:
            reason = token.revocation_reason or "No reason provided."
            errors.append(
                ("TOKEN_REVOKED", f"Token '{token.token_id}' has been revoked: {reason}", None)
            )
        elif token.state == ExecutionState.REJECTED:
            errors.append(
                ("TOKEN_REJECTED", f"Token '{token.token_id}' was rejected during approval.", None)
            )
        elif token.state == ExecutionState.COMPLETED:
            errors.append(
                (
                    "TOKEN_CONSUMED",
                    f"Token '{token.token_id}' has already been consumed (idempotency).",
                    None,
                )
            )
        elif token.state not in (ExecutionState.APPROVED, ExecutionState.ACTIVE):
            errors.append(
                (
                    "TOKEN_NOT_APPROVED",
                    f"Token '{token.token_id}' is in state '{token.state.value}' - must be APPROVED or ACTIVE.",
                    GoverningRule.GR_004,
                )
            )

        # ── Time window check ─────────────────────────────────────────────
        if now > token.expires_at:
            errors.append(
                (
                    "TOKEN_WINDOW_EXPIRED",
                    f"Token '{token.token_id}' execution window has closed (expired {token.expires_at.isoformat()}).",
                    None,
                )
            )

        # ── Approval count check ──────────────────────────────────────────
        if len(token.approved_by) < token.required_approvers:
            errors.append(
                (
                    "INSUFFICIENT_APPROVALS",
                    f"Token requires {token.required_approvers} approver(s) but only "
                    f"{len(token.approved_by)} have approved.",
                    GoverningRule.GR_004,
                )
            )

        # ── Action allowlist check (deny by default, GR-007) ─────────────
        if not token.allowed_actions:
            errors.append(
                (
                    "EMPTY_ALLOWLIST",
                    "Token has an empty allowed_actions list. Deny-by-default: no actions permitted.",
                    GoverningRule.GR_007,
                )
            )
        elif requested_action not in token.allowed_actions:
            errors.append(
                (
                    "ACTION_NOT_ALLOWED",
                    f"Action '{requested_action}' is not in the token allowlist: {token.allowed_actions}. "
                    "Deny-by-default enforced (GR-007).",
                    GoverningRule.GR_007,
                )
            )

        # Target resource check (deny resources outside token scope)
        requested_resources = target_resources or []
        if requested_resources:
            if not token.target_resources:
                errors.append(
                    (
                        "EMPTY_RESOURCE_SCOPE",
                        "Token has no target_resources; scoped execution against resources is denied.",
                        GoverningRule.GR_007,
                    )
                )
            else:
                out_of_scope = [
                    resource
                    for resource in requested_resources
                    if resource not in token.target_resources
                ]
                if out_of_scope:
                    errors.append(
                        (
                            "RESOURCE_NOT_ALLOWED",
                            f"Requested resource(s) {out_of_scope} are outside token scope: "
                            f"{token.target_resources}.",
                            GoverningRule.GR_007,
                        )
                    )

        # ── Rollback plan check (GR-009) ──────────────────────────────────
        if not token.rollback_plan_id:
            errors.append(
                (
                    "NO_ROLLBACK_PLAN",
                    "Token has no rollback_plan_id. Execution blocked per GR-009.",
                    GoverningRule.GR_009,
                )
            )

        if errors:
            # Report the first blocking error (all others are logged as context)
            primary = errors[0]
            for code, msg, rule in errors[1:]:
                logger.warning(
                    "Additional token validation failure",
                    code=code,
                    message=msg,
                    token_id=token.token_id,
                )
            logger.error(
                "Token validation failed - execution BLOCKED",
                code=primary[0],
                token_id=token.token_id,
                actor=requesting_actor,
                action=requested_action,
                total_failures=len(errors),
            )
            raise TokenValidationError(primary[0], primary[1], primary[2])

        logger.info(
            "Token validated - execution ADMITTED",
            token_id=token.token_id,
            actor=requesting_actor,
            action=requested_action,
            domain=token.target_domain.value,
            blast_radius=token.blast_radius.value,
        )
