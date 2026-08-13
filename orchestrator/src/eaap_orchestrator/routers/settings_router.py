"""Runtime settings and configuration diagnostics for the EAAP UI."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from eaap_shared.auth import ActorContext, require_permission
from eaap_shared.enums import DomainType
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

router = APIRouter()
CONFIG_PATH = Path(os.getenv("EAAP_RUNTIME_CONFIG_PATH", ".eaap-runtime-config.json"))


class SettingItem(BaseModel):
    """A safe-to-display setting value."""

    key: str
    label: str
    value: str | None = None
    configured: bool = False
    secret: bool = False
    source: Literal["environment", "derived", "default"] = "environment"
    description: str


class SettingsSection(BaseModel):
    """Grouped settings for one operational area."""

    section_id: str
    title: str
    description: str
    items: list[SettingItem] = Field(default_factory=list)


class IntegrationItem(BaseModel):
    """Enterprise integration visibility record."""

    integration_id: str
    name: str
    category: str
    status: Literal["configured", "partial", "not_configured"]
    capability: str
    provider: str | None = None
    endpoint: str | None = None
    required_keys: list[str] = Field(default_factory=list)
    configured_keys: list[str] = Field(default_factory=list)
    missing_keys: list[str] = Field(default_factory=list)
    secret_keys: list[str] = Field(default_factory=list)
    notes: str
    editable: bool = True


class RuntimeSettingsResponse(BaseModel):
    """Masked runtime settings exposed to operators."""

    service: str = "eaap-orchestrator"
    mode: str
    sections: list[SettingsSection]
    integrations: list[IntegrationItem] = Field(default_factory=list)


class IntegrationUpdateRequest(BaseModel):
    """Editable integration configuration payload."""

    values: dict[str, str] = Field(default_factory=dict)


class SectionUpdateRequest(BaseModel):
    """Editable settings payload for a runtime settings section."""

    values: dict[str, str] = Field(default_factory=dict)


class IntegrationUpdateResponse(BaseModel):
    """Result of saving integration configuration."""

    integration_id: str
    saved_keys: list[str]
    message: str


class SectionUpdateResponse(BaseModel):
    """Result of saving section configuration."""

    section_id: str
    saved_keys: list[str]
    message: str


INTEGRATION_DEFINITIONS: dict[str, dict[str, object]] = {
    "servicenow": {
        "keys": ["ITSM_PROVIDER", "SERVICENOW_URL", "SERVICENOW_USERNAME", "SERVICENOW_PASSWORD"],
        "secret_keys": ["SERVICENOW_PASSWORD"],
    },
    "jira-service-management": {
        "keys": ["ITSM_PROVIDER", "JIRA_URL", "JIRA_USER_EMAIL", "JIRA_API_TOKEN"],
        "secret_keys": ["JIRA_API_TOKEN"],
    },
    "siem": {
        "keys": ["SIEM_PROVIDER", "SIEM_URL", "SIEM_TOKEN"],
        "secret_keys": ["SIEM_TOKEN"],
    },
    "cmdb": {
        "keys": ["CMDB_PROVIDER", "CMDB_URL", "CMDB_TOKEN"],
        "secret_keys": ["CMDB_TOKEN"],
    },
    "pam": {
        "keys": ["PAM_PROVIDER", "PAM_URL", "PAM_TOKEN"],
        "secret_keys": ["PAM_TOKEN"],
    },
    "secrets-manager": {
        "keys": ["EAAP_SECRET_STORAGE_MODE", "VAULT_URL", "VAULT_TOKEN", "VAULT_AUTH_METHOD", "VAULT_KV_MOUNT"],
        "secret_keys": ["VAULT_TOKEN"],
    },
    "gitops": {
        "keys": ["GITOPS_PROVIDER", "GITOPS_REPO_URL", "GITOPS_TOKEN"],
        "secret_keys": ["GITOPS_TOKEN"],
    },
    "cicd": {
        "keys": ["CICD_PROVIDER", "CICD_URL", "CICD_TOKEN"],
        "secret_keys": ["CICD_TOKEN"],
    },
    "monitoring": {
        "keys": ["PROMETHEUS_URL", "GRAFANA_URL", "OTEL_EXPORTER_OTLP_ENDPOINT"],
        "secret_keys": [],
    },
    "evidence-store": {
        "keys": ["QDRANT_URL", "EMBEDDING_MODEL", "QDRANT_API_KEY"],
        "secret_keys": ["QDRANT_API_KEY"],
    },
    "event-bus": {
        "keys": ["NATS_URL"],
        "secret_keys": [],
    },
    "vendor-telemetry": {
        "keys": [
            key
            for domain in DomainType
            if domain not in (DomainType.ORCHESTRATOR, DomainType.GOVERNANCE)
            for key in (
                f"EAAP_VENDOR_{domain.value.upper()}_HEALTH_URL",
                f"EAAP_VENDOR_{domain.value.upper()}_TOKEN",
            )
        ],
        "secret_keys": [
            f"EAAP_VENDOR_{domain.value.upper()}_TOKEN"
            for domain in DomainType
            if domain not in (DomainType.ORCHESTRATOR, DomainType.GOVERNANCE)
        ],
    },
}


def _vendor_setting_keys() -> list[str]:
    return [
        f"EAAP_VENDOR_{domain.value.upper()}_HEALTH_URL"
        for domain in DomainType
        if domain not in (DomainType.ORCHESTRATOR, DomainType.GOVERNANCE)
    ]


SECTION_DEFINITIONS: dict[str, dict[str, object]] = {
    "services": {
        "keys": [
            "GOVERNANCE_SERVICE_URL",
            "POLICY_SERVICE_URL",
            "EVIDENCE_SERVICE_URL",
            "NATS_URL",
            "DATABASE_URL",
        ],
        "secret_keys": ["DATABASE_URL"],
    },
    "identity": {
        "keys": ["OIDC_ISSUER_URL", "OIDC_CLIENT_ID", "JWT_SECRET_KEY", "AUTH_TRUSTED_PROXY_HEADERS"],
        "secret_keys": ["JWT_SECRET_KEY"],
    },
    "rbac": {
        "keys": [
            "EAAP_RBAC_MODEL",
            "EAAP_RBAC_MODE",
            "EAAP_RBAC_DEFAULT_ROLE",
            "EAAP_RBAC_ADMIN_GROUP",
            "EAAP_RBAC_APPROVER_GROUP",
            "EAAP_RBAC_SECURITY_GROUP",
            "EAAP_RBAC_AUDITOR_GROUP",
            "EAAP_RBAC_APPROVER_T2_GROUP",
            "EAAP_RBAC_APPROVER_T3_GROUP",
        ],
        "secret_keys": [],
    },
    "itsm": {
        "keys": [
            "ITSM_PROVIDER",
            "SERVICENOW_URL",
            "SERVICENOW_USERNAME",
            "SERVICENOW_PASSWORD",
            "JIRA_URL",
            "JIRA_USER_EMAIL",
            "JIRA_API_TOKEN",
        ],
        "secret_keys": ["SERVICENOW_PASSWORD", "JIRA_API_TOKEN"],
    },
    "evidence": {
        "keys": ["QDRANT_URL", "QDRANT_API_KEY", "EMBEDDING_MODEL"],
        "secret_keys": ["QDRANT_API_KEY"],
    },
    "vendors": {
        "keys": _vendor_setting_keys(),
        "secret_keys": [],
    },
}


def _load_runtime_config() -> dict[str, str]:
    if not CONFIG_PATH.exists():
        return {}
    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(key): str(value) for key, value in raw.items() if value not in (None, "")}


def _save_runtime_config(config: dict[str, str]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(
        json.dumps(dict(sorted(config.items())), indent=2),
        encoding="utf-8",
    )


def _value(key: str) -> str | None:
    runtime_value = _load_runtime_config().get(key)
    if runtime_value not in (None, ""):
        return runtime_value
    env_value = os.getenv(key)
    return env_value if env_value not in (None, "") else None


def _env(
    key: str,
    label: str,
    description: str,
    *,
    default: str | None = None,
    secret: bool = False,
) -> SettingItem:
    raw = _value(key)
    value = raw if raw not in (None, "") else default
    configured = raw not in (None, "")
    return SettingItem(
        key=key,
        label=label,
        value="configured" if secret and configured else value,
        configured=configured,
        secret=secret,
        source="environment" if configured else ("default" if default else "environment"),
        description=description,
    )


def _configured_keys(keys: list[str]) -> list[str]:
    return [key for key in keys if _value(key) not in (None, "")]


def _integration(
    integration_id: str,
    name: str,
    category: str,
    capability: str,
    required_keys: list[str],
    *,
    provider: str | None = None,
    endpoint_key: str | None = None,
    secret_keys: list[str] | None = None,
    notes: str,
) -> IntegrationItem:
    configured = _configured_keys(required_keys)
    missing = [key for key in required_keys if key not in configured]
    status_value: Literal["configured", "partial", "not_configured"]
    if len(configured) == len(required_keys) and required_keys:
        status_value = "configured"
    elif configured:
        status_value = "partial"
    else:
        status_value = "not_configured"

    return IntegrationItem(
        integration_id=integration_id,
        name=name,
        category=category,
        status=status_value,
        capability=capability,
        provider=provider,
        endpoint=_value(endpoint_key) if endpoint_key else None,
        required_keys=required_keys,
        configured_keys=configured,
        missing_keys=missing,
        secret_keys=secret_keys or [],
        notes=notes,
    )


def _vendor_integration() -> IntegrationItem:
    keys = _vendor_setting_keys()
    configured = _configured_keys(keys)
    status_value: Literal["configured", "partial", "not_configured"]
    if configured:
        status_value = "partial"
    else:
        status_value = "not_configured"
    return IntegrationItem(
        integration_id="vendor-telemetry",
        name="Vendor API Telemetry",
        category="Vendor Platforms",
        status=status_value,
        capability="Read-only live telemetry enrichment for domain recommendations.",
        provider="multi-domain",
        required_keys=keys,
        configured_keys=configured,
        missing_keys=[key for key in keys if key not in configured],
        secret_keys=[key.replace("_HEALTH_URL", "_TOKEN") for key in keys],
        notes="Execution-grade vendor mutations remain disabled until connector contracts are approved.",
    )


@router.get(
    "/runtime",
    response_model=RuntimeSettingsResponse,
    summary="Get masked runtime configuration",
    status_code=status.HTTP_200_OK,
)
async def get_runtime_settings() -> RuntimeSettingsResponse:
    """Return configuration state without exposing secret values."""

    domain_items = [
        SettingItem(
            key=f"EAAP_VENDOR_{domain.value.upper()}_HEALTH_URL",
            label=f"{domain.value.title()} telemetry",
            value=_value(f"EAAP_VENDOR_{domain.value.upper()}_HEALTH_URL") or None,
            configured=bool(_value(f"EAAP_VENDOR_{domain.value.upper()}_HEALTH_URL")),
            description="Optional read-only vendor telemetry endpoint.",
        )
        for domain in DomainType
        if domain not in (DomainType.ORCHESTRATOR, DomainType.GOVERNANCE)
    ]

    return RuntimeSettingsResponse(
        mode=os.getenv("EAAP_RUNTIME_MODE", "local-dev"),
        integrations=[
            _integration(
                "servicenow",
                "ServiceNow",
                "ITSM / CAB",
                "Governance decision write-back to change requests.",
                ["ITSM_PROVIDER", "SERVICENOW_URL", "SERVICENOW_USERNAME", "SERVICENOW_PASSWORD"],
                provider=_value("ITSM_PROVIDER") or "servicenow",
                endpoint_key="SERVICENOW_URL",
                secret_keys=["SERVICENOW_PASSWORD"],
                notes="Requires orchestration requests to include change_request_id.",
            ),
            _integration(
                "jira-service-management",
                "Jira Service Management",
                "ITSM / CAB",
                "Governance summary comments on Jira issues.",
                ["ITSM_PROVIDER", "JIRA_URL", "JIRA_USER_EMAIL", "JIRA_API_TOKEN"],
                provider=_value("ITSM_PROVIDER") or "jira",
                endpoint_key="JIRA_URL",
                secret_keys=["JIRA_API_TOKEN"],
                notes="Alternative ITSM connector for Jira-backed change workflows.",
            ),
            _integration(
                "siem",
                "SIEM",
                "Security Operations",
                "Audit and security event forwarding.",
                ["SIEM_PROVIDER", "SIEM_URL", "SIEM_TOKEN"],
                provider=_value("SIEM_PROVIDER"),
                endpoint_key="SIEM_URL",
                secret_keys=["SIEM_TOKEN"],
                notes="Integration visibility is modelled; event forwarding connector is a production hardening item.",
            ),
            _integration(
                "cmdb",
                "CMDB",
                "Asset and Configuration",
                "Configuration item lookup and change impact enrichment.",
                ["CMDB_PROVIDER", "CMDB_URL", "CMDB_TOKEN"],
                provider=_value("CMDB_PROVIDER"),
                endpoint_key="CMDB_URL",
                secret_keys=["CMDB_TOKEN"],
                notes="CMDB lookups are not yet used in the orchestration path.",
            ),
            _integration(
                "pam",
                "PAM",
                "Privileged Access",
                "Privileged credential checkout for approved execution connectors.",
                ["PAM_PROVIDER", "PAM_URL", "PAM_TOKEN"],
                provider=_value("PAM_PROVIDER"),
                endpoint_key="PAM_URL",
                secret_keys=["PAM_TOKEN"],
                notes="PAM is required before enabling real infrastructure mutation.",
            ),
            _integration(
                "secrets-manager",
                "Secrets Manager",
                "Secrets",
                "Central secret storage for service credentials and tokens.",
                ["EAAP_SECRET_STORAGE_MODE", "VAULT_URL", "VAULT_TOKEN"],
                provider="Vault",
                endpoint_key="VAULT_URL",
                secret_keys=["VAULT_TOKEN"],
                notes="Supports raw local secrets or vault:path#field references for production secret resolution.",
            ),
            _integration(
                "gitops",
                "GitOps",
                "Deployment Automation",
                "Promotion and desired-state deployment workflow.",
                ["GITOPS_PROVIDER", "GITOPS_REPO_URL", "GITOPS_TOKEN"],
                provider=_value("GITOPS_PROVIDER"),
                endpoint_key="GITOPS_REPO_URL",
                secret_keys=["GITOPS_TOKEN"],
                notes="GitOps visibility is tracked; automated promotion remains Phase 3/4 work.",
            ),
            _integration(
                "cicd",
                "CI/CD",
                "Build and Release",
                "Pipeline status, build provenance, and deployment evidence.",
                ["CICD_PROVIDER", "CICD_URL", "CICD_TOKEN"],
                provider=_value("CICD_PROVIDER"),
                endpoint_key="CICD_URL",
                secret_keys=["CICD_TOKEN"],
                notes="CI/CD evidence can be used for future deployment approval decisions.",
            ),
            _integration(
                "monitoring",
                "Monitoring",
                "Observability",
                "Metrics, dashboards, traces, and health visibility.",
                ["PROMETHEUS_URL", "GRAFANA_URL", "OTEL_EXPORTER_OTLP_ENDPOINT"],
                provider="Prometheus / Grafana / OpenTelemetry",
                endpoint_key="PROMETHEUS_URL",
                notes="Docker Compose includes Prometheus, Grafana, and OpenTelemetry Collector.",
            ),
            _integration(
                "evidence-store",
                "Evidence Store",
                "Grounding",
                "Qdrant-backed retrieval for recommendation grounding.",
                ["QDRANT_URL", "EMBEDDING_MODEL"],
                provider="Qdrant",
                endpoint_key="QDRANT_URL",
                secret_keys=["QDRANT_API_KEY"],
                notes="Used by the Evidence Engine for retrieval and ingestion.",
            ),
            _integration(
                "event-bus",
                "NATS JetStream",
                "Event Bus",
                "Durable event fan-out for orchestration, approvals, domain responses, and audit.",
                ["NATS_URL"],
                provider="NATS",
                endpoint_key="NATS_URL",
                notes="HTTP remains the authoritative request/response path.",
            ),
            _vendor_integration(),
        ],
        sections=[
            SettingsSection(
                section_id="services",
                title="Service Endpoints",
                description="Internal control-plane service URLs used by the orchestrator.",
                items=[
                    _env("GOVERNANCE_SERVICE_URL", "Governance", "Governance service base URL."),
                    _env("POLICY_SERVICE_URL", "Policy Engine", "Policy service base URL."),
                    _env("EVIDENCE_SERVICE_URL", "Evidence Engine", "Evidence service base URL."),
                    _env("NATS_URL", "NATS", "NATS JetStream event bus URL."),
                    _env("DATABASE_URL", "PostgreSQL", "Async database URL.", secret=True),
                ],
            ),
            SettingsSection(
                section_id="identity",
                title="Identity and Access",
                description="Authentication and authorization controls.",
                items=[
                    _env("OIDC_ISSUER_URL", "OIDC issuer", "External identity provider issuer URL."),
                    _env("OIDC_CLIENT_ID", "OIDC client", "OIDC client identifier."),
                    _env("JWT_SECRET_KEY", "JWT signing secret", "Local JWT signing secret.", secret=True),
                    _env("AUTH_TRUSTED_PROXY_HEADERS", "Trusted proxy headers", "Allow upstream identity headers from an ingress/proxy.", default="false"),
                ],
            ),
            SettingsSection(
                section_id="rbac",
                title="RBAC",
                description="Role, tenant, and approval-tier authorization model.",
                items=[
                    _env("EAAP_RBAC_MODEL", "RBAC model", "Path or identifier for the RBAC model.", default="security/rbac/rbac-model.yaml"),
                    _env("EAAP_RBAC_MODE", "RBAC mode", "Runtime RBAC enforcement mode.", default="advisory"),
                    _env("EAAP_RBAC_DEFAULT_ROLE", "Default role", "Fallback role for unauthenticated local users.", default="operator"),
                    _env("EAAP_RBAC_ADMIN_GROUP", "Admin group", "Identity provider group mapped to EAAP administrators."),
                    _env("EAAP_RBAC_APPROVER_GROUP", "Approver group", "Identity provider group mapped to approval authority."),
                    _env("EAAP_RBAC_APPROVER_T2_GROUP", "Tier 2 approver group", "Identity provider group mapped to Tier 2 approval authority."),
                    _env("EAAP_RBAC_APPROVER_T3_GROUP", "Tier 3 approver group", "Identity provider group mapped to Tier 3 approval authority."),
                    _env("EAAP_RBAC_AUDITOR_GROUP", "Auditor group", "Identity provider group mapped to cross-tenant audit readers."),
                    _env("EAAP_RBAC_SECURITY_GROUP", "Security group", "Identity provider group mapped to security administrators."),
                ],
            ),
            SettingsSection(
                section_id="itsm",
                title="ITSM and CAB",
                description="Change management write-back integration.",
                items=[
                    _env("ITSM_PROVIDER", "ITSM provider", "Configured ITSM connector."),
                    _env("SERVICENOW_URL", "ServiceNow URL", "ServiceNow instance URL."),
                    _env("SERVICENOW_USERNAME", "ServiceNow user", "ServiceNow service account username."),
                    _env("SERVICENOW_PASSWORD", "ServiceNow password", "ServiceNow service account password.", secret=True),
                    _env("JIRA_URL", "Jira URL", "Jira Service Management base URL."),
                    _env("JIRA_USER_EMAIL", "Jira user", "Jira service account email."),
                    _env("JIRA_API_TOKEN", "Jira API token", "Jira API token.", secret=True),
                ],
            ),
            SettingsSection(
                section_id="evidence",
                title="Evidence and Grounding",
                description="Evidence retrieval and embedding configuration.",
                items=[
                    _env("QDRANT_URL", "Qdrant URL", "Qdrant vector database URL."),
                    _env("QDRANT_API_KEY", "Qdrant API key", "Qdrant API key.", secret=True),
                    _env("EMBEDDING_MODEL", "Embedding model", "Sentence-transformer embedding model.", default="sentence-transformers/all-MiniLM-L6-v2"),
                ],
            ),
            SettingsSection(
                section_id="vendors",
                title="Vendor Telemetry",
                description="Optional read-only live vendor telemetry endpoints.",
                items=domain_items,
            ),
        ],
    )


@router.put(
    "/integrations/{integration_id}",
    response_model=IntegrationUpdateResponse,
    summary="Update integration configuration",
    status_code=status.HTTP_200_OK,
)
async def update_integration_settings(
    integration_id: str,
    payload: IntegrationUpdateRequest,
    actor: ActorContext = Depends(require_permission("platform:config:manage")),
) -> IntegrationUpdateResponse:
    """Persist editable integration settings.

    Secrets are write-only from the UI perspective: blank secret fields are ignored,
    and subsequent reads only report configured/unset status.
    """

    definition = INTEGRATION_DEFINITIONS.get(integration_id)
    if not definition:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown integration '{integration_id}'.",
        )

    allowed_keys = set(definition["keys"])  # type: ignore[arg-type]
    secret_keys = set(definition["secret_keys"])  # type: ignore[arg-type]
    unknown = sorted(set(payload.values) - allowed_keys)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported setting key(s): {', '.join(unknown)}",
        )

    config = _load_runtime_config()
    saved: list[str] = []
    for key, value in payload.values.items():
        cleaned = value.strip()
        if key in secret_keys and not cleaned:
            continue
        if cleaned:
            config[key] = cleaned
            saved.append(key)
        else:
            config.pop(key, None)
            saved.append(key)

    _save_runtime_config(config)
    return IntegrationUpdateResponse(
        integration_id=integration_id,
        saved_keys=saved,
        message="Integration configuration saved.",
    )


@router.put(
    "/sections/{section_id}",
    response_model=SectionUpdateResponse,
    summary="Update section configuration",
    status_code=status.HTTP_200_OK,
)
async def update_section_settings(
    section_id: str,
    payload: SectionUpdateRequest,
    actor: ActorContext = Depends(require_permission("platform:config:manage")),
) -> SectionUpdateResponse:
    """Persist editable section settings.

    Environment variables still win at process start/runtime read time. Values saved
    here are used when no environment value is present. Secret fields are write-only:
    a blank secret leaves the current stored value untouched.
    """

    definition = SECTION_DEFINITIONS.get(section_id)
    if not definition:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown settings section '{section_id}'.",
        )

    allowed_keys = set(definition["keys"])  # type: ignore[arg-type]
    secret_keys = set(definition["secret_keys"])  # type: ignore[arg-type]
    unknown = sorted(set(payload.values) - allowed_keys)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported setting key(s): {', '.join(unknown)}",
        )

    config = _load_runtime_config()
    saved: list[str] = []
    for key, value in payload.values.items():
        cleaned = value.strip()
        if key in secret_keys and not cleaned:
            continue
        if cleaned:
            config[key] = cleaned
            saved.append(key)
        else:
            config.pop(key, None)
            saved.append(key)

    _save_runtime_config(config)
    return SectionUpdateResponse(
        section_id=section_id,
        saved_keys=saved,
        message="Section configuration saved.",
    )
