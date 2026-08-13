"""Smoke test the EAAP Docker control-plane spine.

This script proves the local Docker stack can execute the governed path:
health -> orchestrate -> approval when required -> persisted token -> gateway
execution -> audit chain.

It also verifies the approval guard by confirming a T1 request cannot mint a
token before human approval is complete.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from dataclasses import dataclass
from http.client import RemoteDisconnected
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DEFAULT_SERVICES = {
    "orchestrator": "http://127.0.0.1:8000",
    "governance": "http://127.0.0.1:8001",
    "gateway": "http://127.0.0.1:8002",
    "audit": "http://127.0.0.1:8003",
    "approval": "http://127.0.0.1:8004",
    "agents": "http://127.0.0.1:8010",
}


@dataclass
class HttpResult:
    status: int
    body: Any


class SmokeFailure(RuntimeError):
    pass


def identity_headers(user: str, roles: str, tenant_id: str) -> dict[str, str]:
    return {
        "X-EAAP-User": user,
        "X-EAAP-Roles": roles,
        "X-EAAP-Tenant": tenant_id,
    }


def request_json(
    method: str,
    url: str,
    payload: dict[str, Any] | None = None,
    expected: set[int] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 10,
) -> HttpResult:
    expected = expected or {200}
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = Request(
        url,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            **(headers or {}),
        },
    )
    try:
        with urlopen(req, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
            body = json.loads(raw) if raw else None
            result = HttpResult(status=response.status, body=body)
    except HTTPError as exc:
        raw = exc.read().decode("utf-8")
        body = json.loads(raw) if raw else raw
        result = HttpResult(status=exc.code, body=body)
    except (ConnectionResetError, RemoteDisconnected, URLError) as exc:
        raise SmokeFailure(f"Cannot reach {url}: {exc}") from exc
    except TimeoutError as exc:
        raise SmokeFailure(f"Timed out waiting for {method} {url}") from exc

    if result.status not in expected:
        raise SmokeFailure(
            f"{method} {url} returned {result.status}, expected {sorted(expected)}: {result.body}"
        )
    return result


def wait_for_health(services: dict[str, str], timeout_seconds: int) -> None:
    deadline = time.monotonic() + timeout_seconds
    pending = dict(services)
    while pending and time.monotonic() < deadline:
        for name, base_url in list(pending.items()):
            try:
                result = request_json("GET", f"{base_url}/health", timeout=5)
            except SmokeFailure:
                continue
            status = result.body.get("status") if isinstance(result.body, dict) else None
            if status in {"healthy", "degraded"}:
                print(f"[ok] {name} health: {status}")
                pending.pop(name)
        if pending:
            time.sleep(2)

    if pending:
        raise SmokeFailure(f"Timed out waiting for services: {', '.join(sorted(pending))}")


def submit_orchestration(
    orchestrator_url: str,
    correlation_id: str,
    intent: str,
    tenant_id: str,
    submitted_by: str,
    request_timeout: int,
) -> dict[str, Any]:
    payload = {
        "correlation_id": correlation_id,
        "submitted_by": submitted_by,
        "tenant_id": tenant_id,
        "intent": intent,
        "requested_domains": ["nutanix"],
        "context": {
            "accountability_d2_owner": "platform-ops",
            "maintenance_window": "smoke-test-window",
            "smoke_test": True,
        },
    }
    result = request_json(
        "POST",
        f"{orchestrator_url}/v1/orchestrate/",
        payload,
        headers=identity_headers(submitted_by, "orchestrator-user", tenant_id),
        timeout=request_timeout,
    )
    return result.body


def approve_request(
    approval_url: str,
    approval: dict[str, Any],
    required_approvers: int,
    tenant_id: str,
) -> None:
    approval_id = approval["approval_id"]
    for index in range(required_approvers):
        approver = f"smoke-approver-{index + 1}@enterprise.com"
        result = request_json(
            "POST",
            f"{approval_url}/v1/approvals/{approval_id}/decide",
            {
                "approval_id": approval_id,
                "decided_by": approver,
                "decision": "APPROVED",
                "notes": "Docker control-plane smoke approval",
            },
            headers={
                "X-EAAP-User": approver,
                "X-EAAP-Roles": "approver-tier2",
                "X-EAAP-Tenant": tenant_id,
            },
        )
        print(f"[ok] approval {index + 1}/{required_approvers}: {result.body.get('state')}")


def prove_governed_execution(
    services: dict[str, str],
    tenant_id: str,
    submitted_by: str,
    request_timeout: int,
) -> None:
    correlation_id = str(uuid.uuid4())
    response = submit_orchestration(
        services["orchestrator"],
        correlation_id,
        "Assess Nutanix cluster health and report read-only validation status",
        tenant_id,
        submitted_by,
        request_timeout,
    )
    token = response.get("execution_token")
    action = "read"
    if token and token.get("token_id"):
        print(f"[ok] orchestration produced T0 token: {token['token_id']}")
    else:
        approval = response.get("approval_request")
        if not approval:
            raise SmokeFailure(
                "Orchestration returned no execution token and no approval request."
            )
        required_approvers = int(approval.get("required_approvers") or 1)
        approve_request(services["approval"], approval, required_approvers, tenant_id)
        query = urlencode({"tenant_id": tenant_id})
        issued = request_json(
            "POST",
            f"{services['orchestrator']}/v1/orchestrate/{correlation_id}/token?{query}",
            expected={200, 201},
            headers=identity_headers(
                "smoke-platform-admin@enterprise.com",
                "platform-admin",
                tenant_id,
            ),
            timeout=request_timeout,
        )
        token = issued.body
        action = "execute"
        print(f"[ok] post-approval token issued: {token['token_id']}")

    execute_payload = {
        "token_id": token["token_id"],
        "action": action,
        "parameters": {"smoke": True},
        "requesting_actor": submitted_by,
        "tenant_id": tenant_id,
    }
    executed = request_json(
        "POST",
        f"{services['gateway']}/v1/gateway/execute",
        execute_payload,
        headers=identity_headers(submitted_by, "gateway-executor", tenant_id),
    )
    if not executed.body.get("success"):
        raise SmokeFailure(f"Gateway execution did not report success: {executed.body}")
    print("[ok] gateway executed using server-side token_id")

    query = urlencode({"tenant_id": tenant_id})
    chain = request_json(
        "GET",
        f"{services['audit']}/v1/audit/events/{correlation_id}/chain?{query}",
        headers=identity_headers(submitted_by, "orchestrator-user", tenant_id),
    ).body
    event_types = {event["event_type"] for event in chain}
    required_events = {
        "REQUEST_RECEIVED",
        "GOVERNANCE_EVALUATED",
        "TOKEN_ISSUED",
        "EXECUTION_STARTED",
        "EXECUTION_COMPLETED",
    }
    missing = required_events - event_types
    if missing:
        raise SmokeFailure(f"Audit chain missing events: {sorted(missing)}")
    print(f"[ok] audit chain contains governed execution events: {sorted(required_events)}")

    verification = request_json(
        "POST",
        f"{services['audit']}/v1/audit/events/{correlation_id}/verify",
        headers=identity_headers(
            "smoke-security-admin@enterprise.com",
            "security-admin",
            tenant_id,
        ),
    ).body
    if verification.get("integrity") != "intact":
        raise SmokeFailure(f"Audit chain integrity failed: {verification}")
    print("[ok] audit chain integrity: intact")


def prove_approval_guard(
    services: dict[str, str],
    tenant_id: str,
    submitted_by: str,
    request_timeout: int,
) -> None:
    correlation_id = str(uuid.uuid4())
    response = submit_orchestration(
        services["orchestrator"],
        correlation_id,
        "Create a Nutanix VM snapshot for smoke-test validation",
        tenant_id,
        submitted_by,
        request_timeout,
    )
    if response.get("required_approval_tier") == "T0":
        raise SmokeFailure("Expected approval-required request, got T0.")
    query = urlencode({"tenant_id": tenant_id})
    blocked = request_json(
        "POST",
        f"{services['orchestrator']}/v1/orchestrate/{correlation_id}/token?{query}",
        expected={409},
        headers=identity_headers(
            "smoke-platform-admin@enterprise.com",
            "platform-admin",
            tenant_id,
        ),
    )
    detail = blocked.body.get("detail", "")
    if "approval is complete" not in detail:
        raise SmokeFailure(f"Unexpected token issuance guard response: {blocked.body}")
    print("[ok] approval-required request cannot issue token before quorum")


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test the EAAP Docker control plane.")
    parser.add_argument("--timeout", type=int, default=90, help="service health timeout seconds")
    parser.add_argument(
        "--request-timeout",
        type=int,
        default=90,
        help="per-request timeout seconds; allow cold evidence model startup",
    )
    parser.add_argument("--tenant-id", default="tenant-default")
    parser.add_argument("--submitted-by", default="operator@enterprise.com")
    for name, default in DEFAULT_SERVICES.items():
        parser.add_argument(f"--{name}-url", default=default)
    args = parser.parse_args()

    services = {name: getattr(args, f"{name}_url").rstrip("/") for name in DEFAULT_SERVICES}
    try:
        wait_for_health(services, args.timeout)
        prove_governed_execution(
            services,
            args.tenant_id,
            args.submitted_by,
            args.request_timeout,
        )
        prove_approval_guard(
            services,
            args.tenant_id,
            args.submitted_by,
            args.request_timeout,
        )
    except SmokeFailure as exc:
        print(f"[fail] {exc}", file=sys.stderr)
        return 1

    print("[ok] EAAP control-plane smoke passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
