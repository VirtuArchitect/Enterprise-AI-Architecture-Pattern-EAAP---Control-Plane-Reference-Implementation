-- EAAP Control Plane - migration baseline
--
-- The main local-development schema is created by ../init.sql. This migration
-- establishes a durable version ledger so later schema changes can be applied
-- and audited without relying on ad hoc SQL.

CREATE TABLE IF NOT EXISTS schema_migrations (
    version     VARCHAR(32) PRIMARY KEY,
    description TEXT NOT NULL,
    checksum    VARCHAR(64) NOT NULL,
    applied_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO schema_migrations (version, description, checksum)
VALUES (
    '001',
    'baseline schema from deployments/docker/postgres/init.sql',
    'managed-by-init-sql'
)
ON CONFLICT (version) DO NOTHING;
