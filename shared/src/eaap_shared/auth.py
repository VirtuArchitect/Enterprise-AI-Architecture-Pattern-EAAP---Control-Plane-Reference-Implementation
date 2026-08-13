"""Authentication and RBAC helpers for EAAP services.

The local developer stack defaults to advisory mode so the UI remains easy to
run. Production deployments should set EAAP_RBAC_MODE=enforcing and provide
either a verified HS256 JWT or trusted upstream identity headers.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from fastapi import HTTPException, Request, status

from .logging import get_logger

logger = get_logger(__name__)


ROLE_PERMISSIONS: dict[str, set[str]] = {
    "operator": {
        "orchestrator:request:submit",
        "orchestrator:request:read:own",
        "governance:decision:read:own",
        "audit:event:read:own",
    },
    "orchestrator-user": {
        "orchestrator:request:submit",
        "orchestrator:request:read:own",
        "governance:decision:read:own",
        "audit:event:read:own",
    },
    "orchestrator-service": {
        "approval:request:create",
        "audit:event:write",
        "execution:token:issue",
    },
    "approver-tier1": {
        "approval:request:read:all",
        "approval:request:decide:tier1",
        "governance:decision:read:all",
    },
    "approver-tier2": {"approval:request:decide:tier2"},
    "approver-tier3": {"approval:request:decide:tier3", "execution:token:revoke"},
    "domain-agent": {
        "orchestrator:delegation:receive",
        "evidence:bundle:submit",
        "audit:event:write",
    },
    "gateway-executor": {
        "execution:gateway:submit",
        "execution:token:read:own",
    },
    "auditor": {
        "audit:event:read:all",
        "governance:decision:read:all",
        "orchestrator:request:read:all",
        "execution:token:read:all",
    },
    "platform-admin": {
        "agent:registry:manage",
        "policy:rule:manage",
        "platform:config:manage",
        "approval:request:create",
        "approval:request:expire",
        "execution:token:issue",
        "execution:token:revoke",
        "audit:event:read:all",
        "orchestrator:request:read:all",
        "approval:request:read:all",
    },
    "security-admin": {
        "rbac:role:assign",
        "execution:token:revoke:all",
        "vault:secret:manage",
        "audit:chain:verify",
        "audit:event:read:all",
        "platform:config:manage",
    },
}

ROLE_INHERITANCE: dict[str, list[str]] = {
    "approver-tier1": ["orchestrator-user"],
    "approver-tier2": ["approver-tier1"],
    "approver-tier3": ["approver-tier2"],
}

GROUP_ROLE_ENV: dict[str, str] = {
    "EAAP_RBAC_ADMIN_GROUP": "platform-admin",
    "EAAP_RBAC_SECURITY_GROUP": "security-admin",
    "EAAP_RBAC_AUDITOR_GROUP": "auditor",
    "EAAP_RBAC_APPROVER_T3_GROUP": "approver-tier3",
    "EAAP_RBAC_APPROVER_T2_GROUP": "approver-tier2",
    "EAAP_RBAC_APPROVER_GROUP": "approver-tier1",
}

TIER_PERMISSION = {
    "T1": "approval:request:decide:tier1",
    "T2": "approval:request:decide:tier2",
    "T3": "approval:request:decide:tier3",
}

PRODUCTION_LIKE_ENVS = {"prod", "production", "stage", "staging", "uat"}

DEFAULT_SERVICE_ROLES: dict[str, set[str]] = {
    "eaap-orchestrator": {"orchestrator-service"},
    "eaap-execution-gateway": {"gateway-executor"},
    "eaap-gateway": {"gateway-executor"},
    "eaap-approval-workflow": {"orchestrator-service"},
    "eaap-audit": {"domain-agent"},
    "eaap-agents": {"domain-agent"},
}


@dataclass(frozen=True)
class ActorContext:
    subject: str
    tenant_id: str
    roles: set[str] = field(default_factory=set)
    groups: set[str] = field(default_factory=set)
    authenticated: bool = False
    source: str = "local-default"

    @property
    def permissions(self) -> set[str]:
        permissions: set[str] = set()
        for role in expand_roles(self.roles):
            permissions.update(ROLE_PERMISSIONS.get(role, set()))
        return permissions

    def has_permission(self, permission: str) -> bool:
        return permission in self.permissions

    def can_access_tenant(self, tenant_id: str | None) -> bool:
        if not tenant_id or tenant_id == self.tenant_id:
            return True
        return bool({"auditor", "platform-admin", "security-admin"} & expand_roles(self.roles))


def rbac_mode() -> str:
    configured = os.getenv("EAAP_RBAC_MODE")
    if configured:
        mode = configured.strip().lower()
        if mode in {"advisory", "enforcing"}:
            return mode
        logger.warning("Invalid EAAP_RBAC_MODE; falling back to enforcing", configured=mode)
        return "enforcing"
    env_name = (
        os.getenv("EAAP_ENV")
        or os.getenv("APP_ENV")
        or os.getenv("ENVIRONMENT")
        or "development"
    ).strip().lower()
    return "enforcing" if env_name in PRODUCTION_LIKE_ENVS else "advisory"


def expand_roles(roles: Iterable[str]) -> set[str]:
    expanded = {role.strip() for role in roles if role and role.strip()}
    changed = True
    while changed:
        changed = False
        for role in list(expanded):
            for parent in ROLE_INHERITANCE.get(role, []):
                if parent not in expanded:
                    expanded.add(parent)
                    changed = True
    return expanded


def _split_header(value: str | None) -> set[str]:
    if not value:
        return set()
    return {item.strip() for item in value.replace(";", ",").split(",") if item.strip()}


def _b64url_decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def _decode_jwt(token: str) -> dict[str, Any]:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("JWT must contain header, payload, and signature")
    header = json.loads(_b64url_decode(parts[0]))
    payload = json.loads(_b64url_decode(parts[1]))
    secret = os.getenv("JWT_SECRET_KEY")
    if secret:
        algorithm = header.get("alg")
        if algorithm != "HS256":
            raise ValueError("Only HS256 JWT verification is supported in local mode")
        signed = f"{parts[0]}.{parts[1]}".encode()
        expected = hmac.new(secret.encode(), signed, hashlib.sha256).digest()
        actual = _b64url_decode(parts[2])
        if not hmac.compare_digest(expected, actual):
            raise ValueError("JWT signature verification failed")
    elif rbac_mode() == "enforcing":
        raise ValueError("JWT_SECRET_KEY is required when using bearer JWTs in enforcing mode")
    now = int(time.time())
    exp = payload.get("exp")
    if exp is None:
        if rbac_mode() == "enforcing":
            raise ValueError("JWT exp claim is required in enforcing mode")
    elif int(exp) <= now:
        raise ValueError("JWT has expired")
    nbf = payload.get("nbf")
    if nbf is not None and int(nbf) > now:
        raise ValueError("JWT is not valid yet")
    return payload


def _roles_from_groups(groups: set[str]) -> set[str]:
    roles: set[str] = set()
    for env_key, role in GROUP_ROLE_ENV.items():
        configured_group = os.getenv(env_key)
        if configured_group and configured_group in groups:
            roles.add(role)
    return roles


def _claim_set(payload: dict[str, Any], *keys: str) -> set[str]:
    values: set[str] = set()
    for key in keys:
        value = payload.get(key)
        if isinstance(value, str):
            values.update(_split_header(value))
        elif isinstance(value, list):
            values.update(str(item) for item in value if item)
    return values


def _service_roles(service_name: str) -> set[str]:
    env_key = f"EAAP_SERVICE_{service_name.upper().replace('-', '_')}_ROLES"
    configured = os.getenv(env_key)
    if configured:
        return _split_header(configured)
    return set(DEFAULT_SERVICE_ROLES.get(service_name, set()))


def _context_from_service_token(request: Request) -> ActorContext | None:
    service_name = request.headers.get("x-eaap-service")
    provided_token = request.headers.get("x-eaap-service-token")
    if not service_name and not provided_token:
        return None
    expected_token = os.getenv("EAAP_SERVICE_TOKEN")
    if not service_name or not provided_token or not expected_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Service authentication requires X-EAAP-Service and X-EAAP-Service-Token.",
        )
    if not hmac.compare_digest(provided_token, expected_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid service token.",
        )
    roles = _service_roles(service_name)
    if not roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Service '{service_name}' has no configured EAAP roles.",
        )
    tenant_id = request.headers.get("x-eaap-tenant") or os.getenv("EAAP_RBAC_DEFAULT_TENANT")
    if rbac_mode() == "enforcing" and not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Service authentication requires X-EAAP-Tenant in enforcing mode.",
        )
    return ActorContext(
        subject=f"service:{service_name}",
        tenant_id=tenant_id or "tenant-default",
        roles=expand_roles(roles),
        groups=set(),
        authenticated=True,
        source="service-token",
    )


def get_actor_context(request: Request) -> ActorContext:
    service_actor = _context_from_service_token(request)
    if service_actor:
        return service_actor

    authorization = request.headers.get("authorization")
    roles: set[str] = set()
    groups: set[str] = set()
    subject: str | None = None
    tenant_id: str | None = None
    source = "headers"
    authenticated = False

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        try:
            claims = _decode_jwt(token)
        except Exception as exc:
            if rbac_mode() == "enforcing":
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Invalid bearer token: {exc}",
                ) from exc
            logger.warning("Invalid bearer token accepted in advisory mode", error=str(exc))
            claims = {}
        subject = claims.get("sub") or claims.get("preferred_username") or claims.get("email")
        tenant_id = claims.get("tenant_id") or claims.get("tid")
        roles.update(_claim_set(claims, "roles", "eaap_roles"))
        groups.update(_claim_set(claims, "groups", "eaap_groups"))
        source = "bearer-jwt"
        authenticated = bool(subject)

    trusted_headers = os.getenv("AUTH_TRUSTED_PROXY_HEADERS", "false").strip().lower() == "true"
    if rbac_mode() == "enforcing" and not authorization and not trusted_headers:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication is required. Configure bearer JWT or trusted proxy identity headers.",
        )

    if trusted_headers or rbac_mode() != "enforcing":
        subject = subject or request.headers.get("x-eaap-user")
        tenant_id = tenant_id or request.headers.get("x-eaap-tenant")
        roles.update(_split_header(request.headers.get("x-eaap-roles")))
        groups.update(_split_header(request.headers.get("x-eaap-groups")))

    roles.update(_roles_from_groups(groups))

    if rbac_mode() == "enforcing":
        if not subject:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authenticated identity is missing a subject.",
            )
        if not tenant_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authenticated identity is missing a tenant.",
            )
        if not roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Authenticated identity has no EAAP role or mapped group.",
            )
    else:
        subject = subject or os.getenv("EAAP_RBAC_DEFAULT_USER", "operator@enterprise.com")
        tenant_id = tenant_id or os.getenv("EAAP_RBAC_DEFAULT_TENANT", "tenant-default")

    if not roles:
        default_role = os.getenv("EAAP_RBAC_DEFAULT_ROLE", "orchestrator-user")
        roles.add(default_role)

    return ActorContext(
        subject=subject,
        tenant_id=tenant_id,
        roles=expand_roles(roles),
        groups=groups,
        authenticated=authenticated or source == "headers",
        source=source,
    )


def enforce_permission(actor: ActorContext, permission: str) -> None:
    if actor.has_permission(permission):
        return
    message = f"Actor '{actor.subject}' lacks required permission '{permission}'."
    if rbac_mode() == "enforcing":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=message)
    logger.warning(
        "RBAC advisory permission miss",
        actor=actor.subject,
        tenant_id=actor.tenant_id,
        roles=sorted(actor.roles),
        permission=permission,
    )


def enforce_tenant(actor: ActorContext, tenant_id: str | None) -> None:
    if actor.can_access_tenant(tenant_id):
        return
    message = f"Actor '{actor.subject}' cannot access tenant '{tenant_id}'."
    if rbac_mode() == "enforcing":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=message)
    logger.warning(
        "RBAC advisory tenant miss",
        actor=actor.subject,
        actor_tenant=actor.tenant_id,
        requested_tenant=tenant_id,
    )


def require_permission(permission: str) -> Callable[[Request], ActorContext]:
    def dependency(request: Request) -> ActorContext:
        actor = get_actor_context(request)
        enforce_permission(actor, permission)
        return actor

    return dependency


def require_any_permission(*permissions: str) -> Callable[[Request], ActorContext]:
    def dependency(request: Request) -> ActorContext:
        actor = get_actor_context(request)
        if any(actor.has_permission(permission) for permission in permissions):
            return actor
        if rbac_mode() == "enforcing":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Actor '{actor.subject}' lacks any required permission: {', '.join(permissions)}.",
            )
        logger.warning(
            "RBAC advisory any-permission miss",
            actor=actor.subject,
            roles=sorted(actor.roles),
            permissions=list(permissions),
        )
        return actor

    return dependency
