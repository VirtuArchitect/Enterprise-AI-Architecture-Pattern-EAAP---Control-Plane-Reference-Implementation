# Phase 4-8 Implementation Notes

## Phase 4: Real Execution Connectors

EAAP now carries connector contracts in `config/connectors/enterprise-connectors.json`.
The gateway loads `EAAP_CONNECTOR_CONTRACT_FILE` when present and classifies
actions as read-only or mutating. Mutating actions require token scope and a
rollback-plan reference before execution can proceed. Vendor adapters remain a
site-owned implementation boundary.

## Phase 5: Policy And Risk Engine

Policy packs are selectable with `EAAP_POLICY_PACK` or `EAAP_POLICY_PACK_FILE`.
Built-in packs are `balanced`, `strict`, and `autopilot`. Policy evaluation
responses include `policy_pack_id` and `policy_version` so every governance
decision can be tied back to the active policy set.

## Phase 6: Operator Console

The console now sends tenant/user/role identity headers for trusted-header
deployments and includes a Production Readiness view covering identity,
connector governance, policy packs, and release evidence.

## Phase 7: Production Runtime

`scripts/validate_production_runtime.py` validates Kubernetes production overlay
settings, connector contracts, policy packs, threat model, and release readiness
artifacts before an environment is treated as production-ready.

## Phase 8: Trust, Compliance, And Release

Trust and release artifacts live in `docs/trust/THREAT_MODEL.md` and
`docs/release/RELEASE_READINESS.md`. They define core assets, trust boundaries,
controls, residual risks, and release evidence gates.
