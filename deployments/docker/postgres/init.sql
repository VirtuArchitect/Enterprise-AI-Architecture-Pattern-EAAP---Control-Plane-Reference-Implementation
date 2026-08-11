-- EAAP Control Plane - PostgreSQL Schema
-- All tables support append-only audit operations.

-- Audit events table - immutable, append-only per GR-008
CREATE TABLE IF NOT EXISTS audit_events (
    event_id        UUID PRIMARY KEY,
    event_type      VARCHAR(100) NOT NULL,
    correlation_id  UUID NOT NULL,
    occurred_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actor           VARCHAR(255) NOT NULL,
    tenant_id       VARCHAR(255) NOT NULL,
    domain          VARCHAR(100),
    payload         JSONB NOT NULL DEFAULT '{}',
    governing_rules_evaluated TEXT[],
    verdict         VARCHAR(50),
    previous_event_hash VARCHAR(64),
    event_hash      VARCHAR(64) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_correlation ON audit_events(correlation_id);
CREATE INDEX idx_audit_tenant ON audit_events(tenant_id);
CREATE INDEX idx_audit_event_type ON audit_events(event_type);
CREATE INDEX idx_audit_occurred_at ON audit_events(occurred_at);

-- Prevent updates and deletes on audit table (immutability enforcement)
CREATE RULE audit_no_update AS ON UPDATE TO audit_events DO INSTEAD NOTHING;
CREATE RULE audit_no_delete AS ON DELETE TO audit_events DO INSTEAD NOTHING;

-- Orchestration requests
CREATE TABLE IF NOT EXISTS orchestration_requests (
    request_id      UUID PRIMARY KEY,
    correlation_id  UUID NOT NULL UNIQUE,
    tenant_id       VARCHAR(255) NOT NULL,
    submitted_by    VARCHAR(255) NOT NULL,
    submitted_at    TIMESTAMPTZ NOT NULL,
    intent          TEXT NOT NULL,
    context         JSONB NOT NULL DEFAULT '{}',
    change_request_id VARCHAR(255),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_requests_tenant ON orchestration_requests(tenant_id);
CREATE INDEX idx_requests_submitted_at ON orchestration_requests(submitted_at);

-- Orchestration responses
CREATE TABLE IF NOT EXISTS orchestration_responses (
    response_id             UUID PRIMARY KEY,
    correlation_id          UUID NOT NULL REFERENCES orchestration_requests(correlation_id),
    request_id              UUID NOT NULL,
    generated_at            TIMESTAMPTZ NOT NULL,
    decision                VARCHAR(100) NOT NULL,
    governance_verdict      VARCHAR(50) NOT NULL,
    aggregate_confidence    NUMERIC(5,4) NOT NULL,
    required_approval_tier  VARCHAR(10) NOT NULL,
    recommendation          TEXT NOT NULL,
    rationale               TEXT NOT NULL,
    full_response           JSONB NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_responses_correlation ON orchestration_responses(correlation_id);

-- Governance decisions
CREATE TABLE IF NOT EXISTS governance_decisions (
    decision_id             UUID PRIMARY KEY,
    correlation_id          UUID NOT NULL,
    evaluated_at            TIMESTAMPTZ NOT NULL,
    verdict                 VARCHAR(50) NOT NULL,
    aggregate_confidence    NUMERIC(5,4) NOT NULL,
    required_approval_tier  VARCHAR(10) NOT NULL,
    blocking_rules          TEXT[],
    conditional_override    BOOLEAN NOT NULL DEFAULT FALSE,
    full_decision           JSONB NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_governance_correlation ON governance_decisions(correlation_id);
CREATE INDEX idx_governance_verdict ON governance_decisions(verdict);

-- Execution tokens
CREATE TABLE IF NOT EXISTS execution_tokens (
    token_id        UUID PRIMARY KEY,
    correlation_id  UUID NOT NULL,
    issued_at       TIMESTAMPTZ NOT NULL,
    expires_at      TIMESTAMPTZ NOT NULL,
    state           VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    tenant_id       VARCHAR(255) NOT NULL,
    authorized_actor VARCHAR(255) NOT NULL,
    target_domain   VARCHAR(100) NOT NULL,
    blast_radius    VARCHAR(50) NOT NULL,
    rollback_plan_id UUID NOT NULL,
    allowed_actions TEXT[] NOT NULL,
    approved_by     TEXT[],
    idempotency_key UUID NOT NULL UNIQUE,
    issued_for_approval_id UUID,
    revocation_reason TEXT,
    revoked_at      TIMESTAMPTZ,
    full_token      JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tokens_correlation ON execution_tokens(correlation_id);
CREATE INDEX idx_tokens_state ON execution_tokens(state);
CREATE INDEX idx_tokens_expires_at ON execution_tokens(expires_at);
CREATE INDEX idx_tokens_approval ON execution_tokens(issued_for_approval_id);

-- Execution attempts - durable idempotency cache for gateway executions
CREATE TABLE IF NOT EXISTS execution_attempts (
    idempotency_key UUID PRIMARY KEY,
    token_id        UUID NOT NULL REFERENCES execution_tokens(token_id),
    action          VARCHAR(255) NOT NULL,
    tenant_id       VARCHAR(255) NOT NULL,
    actor           VARCHAR(255) NOT NULL,
    state           VARCHAR(50) NOT NULL,
    result          JSONB,
    error           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ
);

CREATE INDEX idx_execution_attempts_token ON execution_attempts(token_id);
CREATE INDEX idx_execution_attempts_tenant ON execution_attempts(tenant_id);

-- Rollback plans
CREATE TABLE IF NOT EXISTS rollback_plans (
    plan_id         UUID PRIMARY KEY,
    correlation_id  UUID NOT NULL,
    created_by      VARCHAR(255) NOT NULL,
    target_domain   VARCHAR(100) NOT NULL,
    rollback_steps  TEXT[] NOT NULL,
    full_plan       JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Approval requests
CREATE TABLE IF NOT EXISTS approval_requests (
    approval_id         UUID PRIMARY KEY,
    correlation_id      UUID NOT NULL,
    tier                VARCHAR(10) NOT NULL,
    required_approvers  INT NOT NULL,
    state               VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    expires_at          TIMESTAMPTZ NOT NULL,
    approved_by         TEXT[],
    rejected_by         VARCHAR(255),
    rejection_reason    TEXT,
    change_request_id   VARCHAR(255),
    full_request        JSONB NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_approvals_correlation ON approval_requests(correlation_id);
CREATE INDEX idx_approvals_state ON approval_requests(state);
CREATE INDEX idx_approvals_expires ON approval_requests(expires_at);
