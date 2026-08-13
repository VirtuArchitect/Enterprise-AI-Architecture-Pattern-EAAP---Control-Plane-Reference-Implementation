"""Phase 5 assurance checks for operational artifacts."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_prometheus_alerts_are_configured():
    alerts = yaml.safe_load((ROOT / "deployments/docker/prometheus/alerts.yml").read_text())
    names = {
        rule["alert"]
        for group in alerts["groups"]
        for rule in group["rules"]
        if "alert" in rule
    }
    assert {
        "EAAPServiceDown",
        "EAAPHighServerErrorRate",
        "EAAPHighRequestLatencyP95",
        "EAAPAuditServiceUnavailable",
    }.issubset(names)


def test_backup_restore_runbook_and_scripts_exist():
    required = [
        "scripts/backup/backup-compose.ps1",
        "scripts/backup/restore-compose.ps1",
        "docs/runbooks/RB-005-backup-restore.md",
        "docs/runbooks/RB-006-slo-alert-response.md",
    ]
    for path in required:
        assert (ROOT / path).exists(), path


def test_production_ingress_requires_client_certificate():
    ingress = yaml.safe_load(
        (ROOT / "deployments/kubernetes/overlays/prod/ingress.yaml").read_text()
    )
    annotations = ingress["metadata"]["annotations"]
    assert annotations["nginx.ingress.kubernetes.io/auth-tls-verify-client"] == "on"
    assert "nginx.ingress.kubernetes.io/auth-tls-secret" in annotations

