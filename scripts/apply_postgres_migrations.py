"""Apply ordered EAAP PostgreSQL SQL migrations.

Requires asyncpg, which is already installed with the service packages. This is
an operations helper for existing databases; new local Docker volumes also load
the baseline ledger during container initialization.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import asyncpg
from validate_postgres_migrations import validate_migrations


def normalize_database_url(url: str) -> str:
    """Convert SQLAlchemy asyncpg URLs to asyncpg-compatible PostgreSQL URLs."""
    if url.startswith("postgresql+asyncpg://"):
        parts = urlsplit(url)
        return urlunsplit(("postgresql", parts.netloc, parts.path, parts.query, parts.fragment))
    return url


async def ensure_ledger(conn: asyncpg.Connection) -> None:
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version     VARCHAR(32) PRIMARY KEY,
            description TEXT NOT NULL,
            checksum    VARCHAR(64) NOT NULL,
            applied_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )


async def apply_migrations(database_url: str, migration_dir: Path) -> list[str]:
    errors = validate_migrations(migration_dir)
    if errors:
        raise RuntimeError("; ".join(errors))

    applied: list[str] = []
    conn = await asyncpg.connect(normalize_database_url(database_url))
    try:
        await ensure_ledger(conn)
        for path in sorted(migration_dir.glob("*.sql")):
            version, description = path.stem.split("_", 1)
            sql = path.read_text(encoding="utf-8")
            checksum = hashlib.sha256(sql.encode("utf-8")).hexdigest()
            row = await conn.fetchrow(
                "SELECT checksum FROM schema_migrations WHERE version = $1",
                version,
            )
            if row:
                if row["checksum"] not in {checksum, "managed-by-init-sql"}:
                    raise RuntimeError(
                        f"migration {version} checksum mismatch; refusing to continue"
                    )
                continue
            async with conn.transaction():
                await conn.execute(sql)
                await conn.execute(
                    """
                    INSERT INTO schema_migrations (version, description, checksum)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (version) DO NOTHING
                    """,
                    version,
                    description.replace("_", " "),
                    checksum,
                )
            applied.append(path.name)
    finally:
        await conn.close()
    return applied


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply EAAP PostgreSQL migrations.")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("DATABASE_URL"),
        help="PostgreSQL URL; defaults to DATABASE_URL",
    )
    parser.add_argument(
        "--path",
        default="deployments/docker/postgres/migrations",
        help="migration directory",
    )
    args = parser.parse_args()
    if not args.database_url:
        print("[fail] --database-url or DATABASE_URL is required", file=sys.stderr)
        return 1

    try:
        applied = asyncio.run(apply_migrations(args.database_url, Path(args.path)))
    except Exception as exc:
        print(f"[fail] {exc}", file=sys.stderr)
        return 1

    if applied:
        print("[ok] applied migrations: " + ", ".join(applied))
    else:
        print("[ok] database schema already current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
