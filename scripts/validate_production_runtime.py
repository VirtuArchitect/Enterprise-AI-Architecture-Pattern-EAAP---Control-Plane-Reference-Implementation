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
    "config/evidence/provenance-policy.json",
    "config/identity/oidc-jwks.example.json",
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
        if connector.get("mutating_actions") and connector.get("dry_run_required_for_mutation") is not True:
            errors.append(f"{domain}: mutating actions require dry_run_required_for_mutation")
        if connector.get("external_change_id_required") is not True:
            errors.append(f"{domain}: external_change_id_required must be true")
        if connector.get("evidence_required") is not True:
            errors.append(f"{domain}: evidence_required must be true")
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


def validate_identity_readiness(root: Path) -> list[str]:
    errors: list[str] = []
    path = root / "config/identity/oidc-jwks.example.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    for key in ["issuer", "client_id", "jwks_url", "required_claims", "role_claims"]:
        if not payload.get(key):
            errors.append(f"identity readiness file must define {key}")
    required_claims = set(payload.get("required_claims", []))
    for claim in ["sub", "tenant_id"]:
        if claim not in required_claims:
            errors.append(f"identity required_claims must include {claim}")
    mappings = payload.get("group_role_mappings", {})
    for role in ["platform-admin", "security-admin", "auditor"]:
        if role not in set(mappings.values()):
            errors.append(f"identity group_role_mappings must include {role}")
    return errors


def validate_evidence_provenance(root: Path) -> list[str]:
    errors: list[str] = []
    path = root / "config/evidence/provenance-policy.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("require_signature_in_production") is not True:
        errors.append("evidence provenance must require signatures in production")
    fields = set(payload.get("required_fields", []))
    for field in ["document_hash", "source", "evidence_class", "domain", "signer", "signature"]:
        if field not in fields:
            errors.append(f"evidence provenance required_fields must include {field}")
    statuses = set(payload.get("accepted_statuses", []))
    if "signed" not in statuses:
        errors.append("evidence provenance accepted_statuses must include signed")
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
        *validate_identity_readiness(root),
        *validate_evidence_provenance(root),
    ]
    if errors:
        for error in errors:
            print(f"[fail] {error}", file=sys.stderr)
        return 1
    print("[ok] EAAP production readiness artifacts validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
