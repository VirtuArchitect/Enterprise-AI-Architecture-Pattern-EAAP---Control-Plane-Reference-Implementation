"""Dependency-light checks for EAAP Kubernetes manifest readiness."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REQUIRED_FILES = [
    "deployments/kubernetes/base/kustomization.yaml",
    "deployments/kubernetes/base/namespace.yaml",
    "deployments/kubernetes/base/configmap.yaml",
    "deployments/kubernetes/base/secret.example.yaml",
    "deployments/kubernetes/base/networkpolicy.yaml",
    "deployments/kubernetes/base/application-services.yaml",
    "deployments/kubernetes/overlays/prod/kustomization.yaml",
    "deployments/kubernetes/overlays/prod/ingress.yaml",
]

BASE_RESOURCES = [
    "namespace.yaml",
    "configmap.yaml",
    "secret.example.yaml",
    "stateful-services.yaml",
    "orchestrator-deployment.yaml",
    "governance-deployment.yaml",
    "application-services.yaml",
    "observability.yaml",
    "networkpolicy.yaml",
]

PROD_MARKERS = [
    "EAAP_ENV",
    "production",
    "EAAP_RBAC_MODE",
    "enforcing",
    "EVIDENCE_REQUIRE_SIGNATURE",
    "EAAP_SECRET_STORAGE_MODE",
    "vault",
]


def validate(root: Path) -> list[str]:
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        if not (root / relative).exists():
            errors.append(f"missing Kubernetes artifact: {relative}")

    base = (root / "deployments/kubernetes/base/kustomization.yaml").read_text(encoding="utf-8")
    for resource in BASE_RESOURCES:
        if resource not in base:
            errors.append(f"base kustomization must include {resource}")

    network = (root / "deployments/kubernetes/base/networkpolicy.yaml").read_text(encoding="utf-8")
    for marker in ["kind: NetworkPolicy", "policyTypes", "Ingress", "Egress"]:
        if marker not in network:
            errors.append(f"network policy must include {marker}")

    prod = (root / "deployments/kubernetes/overlays/prod/kustomization.yaml").read_text(
        encoding="utf-8"
    )
    for marker in PROD_MARKERS:
        if marker not in prod:
            errors.append(f"production overlay must include {marker}")

    ingress = (root / "deployments/kubernetes/overlays/prod/ingress.yaml").read_text(
        encoding="utf-8"
    )
    for marker in ["kind: Ingress", "tls:", "eaap"]:
        if marker not in ingress:
            errors.append(f"production ingress must include {marker}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate EAAP Kubernetes manifests.")
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args()
    errors = validate(Path(args.root).resolve())
    if errors:
        for error in errors:
            print(f"[fail] {error}", file=sys.stderr)
        return 1
    print("[ok] EAAP Kubernetes manifests validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
