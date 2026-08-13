"""Validate production readiness artifacts before applying EAAP manifests."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED_FILES = [
    "deployments/kubernetes/base/configmap.yaml",
    "deployments/kubernetes/base/secret.example.yaml",
    "deployments/kubernetes/overlays/prod/kustomization.yaml",
    "deployments/docker/postgres/migrations/001_baseline_schema_version.sql",
    "config/connectors/enterprise-connectors.json",
    "config/policy-packs/balanced.json",
    "config/policy-packs/strict.json",
    "docs/trust/THREAT_MODEL.md",
    "docs/release/RELEASE_READINESS.md",
]


def validate_connector_contracts(root: Path) -> list[str]:
    errors: list[str] = []
    path = root / "config/connectors/enterprise-connectors.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    connectors = payload.get("connectors", [])
    if not connectors:
        errors.append("connector contract file contains no connectors")
    for connector in connectors:
        domain = connector.get("domain", "<unknown>")
        if not connector.get("owner_team"):
            errors.append(f"{domain}: owner_team is required")
        if not connector.get("read_only_actions"):
            errors.append(f"{domain}: read_only_actions is required")
        if connector.get("mutating_actions") and not connector.get("rollback_required_actions"):
            errors.append(f"{domain}: mutating actions require rollback_required_actions")
        if connector.get("external_change_id_required") is not True:
            errors.append(f"{domain}: external_change_id_required must be true")
    return errors


def validate_policy_packs(root: Path) -> list[str]:
    errors: list[str] = []
    for path in sorted((root / "config/policy-packs").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not payload.get("pack_id"):
            errors.append(f"{path.name}: pack_id is required")
        if not payload.get("version"):
            errors.append(f"{path.name}: version is required")
        if not payload.get("rules"):
            errors.append(f"{path.name}: at least one policy rule is required")
    return errors


def validate_text_artifacts(root: Path) -> list[str]:
    errors: list[str] = []
    for relative in REQUIRED_FILES:
        path = root / relative
        if not path.exists():
            errors.append(f"missing required artifact: {relative}")
    prod_overlay = (root / "deployments/kubernetes/overlays/prod/kustomization.yaml").read_text(
        encoding="utf-8"
    )
    for expected in ["EAAP_ENV", "production", "EAAP_RBAC_MODE", "enforcing"]:
        if expected not in prod_overlay:
            errors.append(f"production overlay must contain {expected}")
    migration = (
        root / "deployments/docker/postgres/migrations/001_baseline_schema_version.sql"
    ).read_text(encoding="utf-8")
    for expected in ["schema_migrations", "001", "baseline schema"]:
        if expected not in migration:
            errors.append(f"baseline PostgreSQL migration must contain {expected}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate EAAP production readiness artifacts.")
    parser.add_argument("--root", default=".", help="repository root")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    errors = [
        *validate_text_artifacts(root),
        *validate_connector_contracts(root),
        *validate_policy_packs(root),
    ]
    if errors:
        for error in errors:
            print(f"[fail] {error}", file=sys.stderr)
        return 1
    print("[ok] EAAP production readiness artifacts validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
