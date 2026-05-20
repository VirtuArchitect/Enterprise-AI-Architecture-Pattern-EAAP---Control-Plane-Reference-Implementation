# EAAP Control Plane - Vault Policy
# Least-privilege access for each service

# ── Orchestrator ──────────────────────────────────────────────────────────
path "secret/data/eaap/orchestrator/*" {
  capabilities = ["read"]
}

# ── Governance Engine ─────────────────────────────────────────────────────
path "secret/data/eaap/governance/*" {
  capabilities = ["read"]
}

# ── Execution Gateway (needs infrastructure credentials) ──────────────────
path "secret/data/eaap/gateway/connectors/*" {
  capabilities = ["read"]
}
path "secret/data/eaap/gateway/tokens/*" {
  capabilities = ["read", "create", "update"]
}

# ── Database credentials ──────────────────────────────────────────────────
path "database/creds/eaap-db-role" {
  capabilities = ["read"]
}

# ── PKI for mTLS certificates ─────────────────────────────────────────────
path "pki/issue/eaap-service" {
  capabilities = ["create", "update"]
}

# ── Audit service (read-only) ─────────────────────────────────────────────
path "secret/data/eaap/audit/*" {
  capabilities = ["read"]
}

# Block all other paths
path "*" {
  capabilities = ["deny"]
}
