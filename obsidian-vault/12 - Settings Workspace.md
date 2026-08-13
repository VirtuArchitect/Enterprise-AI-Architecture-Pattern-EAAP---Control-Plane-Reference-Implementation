# Settings Workspace

Tags: #eaap #ui #settings #phase-3

The UI now includes a first-class Settings page.

URL:

```text
http://localhost:3000/settings
```

## Purpose

The Settings workspace gives operators a controlled configuration surface without exposing secrets in the browser.

## Sub-Sections

- Configuration
- Operator Defaults
- Enterprise Ecosystem
- Services
- Identity
- RBAC
- ITSM
- Evidence
- Vendors

## Editable Operator Defaults

These values are saved to browser local storage:

- Tenant
- User
- Default environment
- Default urgency
- Approval queue filter
- History result limit

## RBAC

RBAC is now a first-class settings sub-section rather than being hidden under Identity.

Visible RBAC settings:

- `EAAP_RBAC_MODEL`
- `EAAP_RBAC_MODE`
- `EAAP_RBAC_DEFAULT_ROLE`
- `EAAP_RBAC_ADMIN_GROUP`
- `EAAP_RBAC_APPROVER_GROUP`

These settings are consumed by Request Intake and History Search.

## Runtime Diagnostics

The UI calls:

```text
GET /v1/settings/runtime
```

The endpoint returns masked runtime configuration grouped by:

- Service endpoints
- Identity and access
- ITSM and CAB
- Evidence and grounding
- Vendor telemetry

## Integration Visibility

The Settings page includes an enterprise ecosystem matrix for:

- ServiceNow
- Jira Service Management
- SIEM
- CMDB
- PAM
- Secrets Manager
- GitOps
- CI/CD
- Monitoring
- Evidence Store
- NATS JetStream
- Vendor API Telemetry

Each card shows:

- Category
- Provider
- Endpoint
- Configured keys
- Missing keys through status
- Operational notes
- Edit action for allowed configuration keys

Statuses:

- `Configured`: all required integration keys are present.
- `Partial`: at least one required key is present, but one or more are missing.
- `Not configured`: no required keys are present.

## Editing Integrations

Each integration card has an edit action. The form writes configuration through:

```text
PUT /v1/settings/integrations/{integration_id}
```

Supported editable integration groups:

- `servicenow`
- `jira-service-management`
- `siem`
- `cmdb`
- `pam`
- `secrets-manager`
- `gitops`
- `cicd`
- `monitoring`
- `evidence-store`
- `event-bus`
- `vendor-telemetry`

Secrets are write-only. The UI never receives secret values back from the runtime endpoint.

## Secret Handling

Secret values are never returned to the UI. The page displays only whether a secret is configured.

Masked examples:

- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `SERVICENOW_PASSWORD`
- `JIRA_API_TOKEN`
- `QDRANT_API_KEY`

## Phase 3 Boundary

This is the Phase 3 settings foundation. Full production configuration mutation should be server-side, RBAC-protected, audited, and backed by Vault or an enterprise secret manager.
