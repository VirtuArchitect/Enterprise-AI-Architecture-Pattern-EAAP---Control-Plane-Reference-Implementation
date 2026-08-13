# RB-007: Identity And RBAC Recovery

**Document ID:** EAAP-CP-RB-007
**Version:** 1.0
**Date:** 2026-08-12

## Purpose

Recover from identity, tenant, role, JWT, trusted-header, or service-token
failures in EAAP.

## Symptoms

- Protected endpoint returns `401` or `403`.
- Requests fail after switching to `EAAP_ENV=production`.
- Trusted proxy headers are ignored.
- Service-to-service calls fail with invalid service token.
- Operators can see or act on the wrong tenant.

## Immediate Safety Actions

1. Pause mutating execution.
2. Keep audit and read-only lookup services online if possible.
3. Capture request headers, subject, tenant, roles, and correlation IDs.
4. Confirm whether the environment is advisory or enforcing.

## Configuration Checks

```powershell
docker compose exec eaap-orchestrator env | Select-String "EAAP_ENV|EAAP_RBAC_MODE|AUTH_TRUSTED_PROXY_HEADERS|JWT_SECRET_KEY|EAAP_SERVICE_TOKEN"
docker compose exec eaap-execution-gateway env | Select-String "EAAP_ENV|EAAP_RBAC_MODE|AUTH_TRUSTED_PROXY_HEADERS|EAAP_SERVICE_TOKEN"
```

Expected production-like settings:

- `EAAP_ENV=production`
- `EAAP_RBAC_MODE=enforcing`
- `AUTH_TRUSTED_PROXY_HEADERS=true` only behind a trusted identity proxy.
- `JWT_SECRET_KEY` set and rotated.
- `EAAP_SERVICE_TOKEN` set and rotated.

## Trusted Header Recovery

1. Confirm the request path is behind the approved proxy.
2. Confirm the proxy sends:
   - `X-EAAP-User`
   - `X-EAAP-Tenant`
   - `X-EAAP-Roles`
3. Confirm roles include the required permission.
4. Confirm tenant in the URL or payload matches `X-EAAP-Tenant` unless the role
   is `auditor`, `platform-admin`, or `security-admin`.

## JWT Recovery

1. Confirm `Authorization: Bearer <token>` is present.
2. Confirm the JWT has `sub`, `tenant_id` or `tid`, and `roles` or
   `eaap_roles`.
3. Confirm `exp` is present and not expired.
4. Confirm signing secret and algorithm match local HS256 configuration.
5. For enterprise production, replace local HS256 with the site-approved
   OIDC/JWKS integration before live use.

## Service Token Recovery

1. Confirm both headers are present:
   - `X-EAAP-Service`
   - `X-EAAP-Service-Token`
2. Confirm `EAAP_SERVICE_TOKEN` matches the secret presented by the caller.
3. Confirm the service name maps to the expected role.
4. Rotate the service token if exposure is suspected.

## Validation

```powershell
python scripts\smoke_control_plane.py --timeout 120 --request-timeout 120
python scripts\validate_production_runtime.py
```

## Closure Criteria

- Failed identity mode is understood and documented.
- Tenant boundary behavior is verified.
- Smoke test passes.
- Token or JWT secret is rotated if exposure is suspected.
- Follow-up tests or proxy configuration changes are assigned.
