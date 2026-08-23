"""Generate a release evidence checklist for an EAAP release candidate."""

from __future__ import annotations

import argparse
import subprocess
from datetime import datetime, timezone
from pathlib import Path


def run_git(args: list[str]) -> str:
    try:
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return "unknown"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate EAAP release evidence markdown.")
    parser.add_argument("--version", required=True, help="release version or candidate")
    parser.add_argument("--output", default=None, help="output markdown path")
    args = parser.parse_args()

    version_slug = args.version.replace("/", "-")
    output = Path(args.output or f"docs/release/evidence-{version_slug}.md")
    commit = run_git(["rev-parse", "HEAD"])
    branch = run_git(["branch", "--show-current"])
    generated_at = datetime.now(timezone.utc).isoformat()
    content = f"""# EAAP Release Evidence: {args.version}

Generated: {generated_at}

## Source

- Branch: `{branch}`
- Commit: `{commit}`

## Required Checks

- [ ] `python -m pytest -q`
- [ ] `python -m ruff check shared governance orchestrator execution-gateway agents audit approval-workflow policy-engine evidence-engine sdk scripts`
- [ ] `python -m bandit -r shared governance orchestrator execution-gateway agents audit approval-workflow policy-engine evidence-engine sdk -ll`
- [ ] `npm --prefix ui run type-check`
- [ ] `npm --prefix ui run build`
- [ ] `python scripts/validate_postgres_migrations.py`
- [ ] `python scripts/validate_kubernetes_manifests.py`
- [ ] `python scripts/validate_production_runtime.py`
- [ ] `docker compose config --quiet`
- [ ] `python scripts/smoke_control_plane.py --timeout 120 --request-timeout 120`

## Release Evidence

- [ ] Public claims reviewed against `STATUS.md`.
- [ ] GitHub Pages demo checked if UI changed.
- [ ] Connector contracts reviewed for dry-run, rollback, evidence, and change-ID gates.
- [ ] OIDC/JWKS identity readiness reviewed for production-like use.
- [ ] Evidence provenance policy reviewed.
- [ ] SBOM and container vulnerability scan attached when publishing a release.

## Residual Risks

- GitHub Pages is static-only unless a separately hosted backend is configured.
- Production identity, secrets, mTLS, and live connector credentials remain site-owned controls.
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    print(f"[ok] wrote {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
