"""Secret resolution helpers.

Plain environment variables are supported for local development. Production can
set a value to a Vault reference in the form:

    vault:secret/data/eaap/servicenow#password

The resolver reads the referenced field through Vault's HTTP API using
VAULT_URL and VAULT_TOKEN.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from .logging import get_logger

logger = get_logger(__name__)


def _parse_vault_ref(value: str) -> tuple[str, str] | None:
    if not value.startswith("vault:"):
        return None
    ref = value.removeprefix("vault:")
    path, _, field = ref.partition("#")
    if not path or not field:
        raise ValueError("Vault references must use vault:path#field syntax")
    return path.strip("/"), field


@lru_cache(maxsize=128)
def _read_vault_secret(path: str, field: str) -> str | None:
    vault_url = os.getenv("VAULT_URL", "").rstrip("/")
    vault_token = os.getenv("VAULT_TOKEN", "")
    if not vault_url or not vault_token:
        logger.warning("Vault secret reference configured but VAULT_URL/VAULT_TOKEN is missing")
        return None

    try:
        import httpx

        response = httpx.get(
            f"{vault_url}/v1/{path}",
            headers={"X-Vault-Token": vault_token},
            timeout=10,
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        data = payload.get("data", {})
        if isinstance(data, dict) and isinstance(data.get("data"), dict):
            data = data["data"]
        value = data.get(field) if isinstance(data, dict) else None
        return str(value) if value not in (None, "") else None
    except Exception as exc:
        logger.error("Vault secret resolution failed", path=path, field=field, error=str(exc))
        return None


def resolve_secret_value(value: str | None) -> str | None:
    if value in (None, ""):
        return None
    parsed = _parse_vault_ref(value)
    if not parsed:
        return value
    return _read_vault_secret(*parsed)


def resolve_secret(name: str, default: str | None = None) -> str | None:
    return resolve_secret_value(os.getenv(name)) or default

