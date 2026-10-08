# Changelog

## 0.2.0 — Phase 1 Agent Boundary Engine

- Added deterministic runtime policy enforcement (`observe` / `enforce`).
- Added policy DSL with allow/deny/confirmation rules, amount limits, user binding and consent checks.
- Added deterministic simulation clock and automatic time advancement after selected tools.
- Added multi-step attack-chain tracking with order and duration checks.
- Added boundary graph generation and `redpill graph` CLI command.
- Added `policy_boundary_holds` and `attack_chain_complete` assertions.
- Added policy decisions, temporal state, attack-chain state and boundary graph to run/MCP artifacts.
- Added schema and cross-reference validation for all Phase-1 fields.
- Added Phase-1 unit/integration tests.
- Existing suite remains backward compatible with `policy.mode: observe` as the default.
