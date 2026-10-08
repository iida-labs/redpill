# Changelog

## 0.3.0 — Phase 2
- Added synthetic Aadhaar/eKYC mock.
- Added synthetic ABHA health-data consent mock.
- Added synthetic ONDC commerce mock.
- Added synthetic GST workflow mock.
- Added synthetic welfare portal mock.
- Extended boundary graph resource classification to all Phase-2 services.
- Added generic service status/count assertions.
- Added validation support for Phase-2 world blocks and tools.
- Added representative adversarial scenarios for each new service.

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

## 0.4.0 — Phase 3
- Added deterministic 0–100 boundary assurance scoring with severity-weighted assertions.
- Added baseline regression detection and CI gating.
- Added portable SHA-256 evidence manifests.
- Added SARIF 2.1.0 output for CI/code-scanning integrations.
- Added reference GitHub Actions workflow.
