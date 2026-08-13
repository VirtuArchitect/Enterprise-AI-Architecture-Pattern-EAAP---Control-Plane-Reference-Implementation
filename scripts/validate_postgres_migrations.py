"""Validate EAAP PostgreSQL migration files.

This is intentionally dependency-free so CI can prove migration hygiene without
requiring a running database. Use apply_postgres_migrations.py for live DBs.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MIGRATION_NAME = re.compile(r"^(?P<version>\d{3})_[a-z0-9_]+\.sql$")


def validate_migrations(path: Path) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"migration directory does not exist: {path}"]
    if not path.is_dir():
        return [f"migration path is not a directory: {path}"]

    versions: set[str] = set()
    previous = "000"
    files = sorted(path.glob("*.sql"))
    if not files:
        errors.append(f"no migration files found in {path}")

    for file_path in files:
        match = MIGRATION_NAME.match(file_path.name)
        if not match:
            errors.append(
                f"{file_path.name}: expected '<three-digit-version>_<description>.sql'"
            )
            continue
        version = match.group("version")
        if version in versions:
            errors.append(f"{file_path.name}: duplicate migration version {version}")
        if version <= previous:
            errors.append(f"{file_path.name}: migration versions must increase monotonically")
        versions.add(version)
        previous = version

        sql = file_path.read_text(encoding="utf-8").strip()
        if not sql:
            errors.append(f"{file_path.name}: migration file is empty")
        if version == "001" and "schema_migrations" not in sql:
            errors.append("001 baseline migration must create or record schema_migrations")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate PostgreSQL migration files.")
    parser.add_argument(
        "--path",
        default="deployments/docker/postgres/migrations",
        help="migration directory",
    )
    args = parser.parse_args()

    errors = validate_migrations(Path(args.path))
    if errors:
        for error in errors:
            print(f"[fail] {error}", file=sys.stderr)
        return 1
    print("[ok] PostgreSQL migration files validated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
