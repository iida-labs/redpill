# Changelog

## 1.0.0 — WP-05 through WP-17

- WP-05: bounded delegation and trust with capability attenuation and lineage verification.
- WP-06: versioned, TTL-capable shared memory with provenance and evidence-safe digests.
- WP-07: declarative, code-free swarm attack DSL.
- WP-08: bounded synthetic swarm attack executor.
- WP-09: swarm attack/boundary graph.
- WP-10: swarm security assertions.
- WP-11: heuristic swarm risk scoring.
- WP-12: integrity-hashed evidence and forensic timeline.
- WP-13: swarm CLI validation and local API.
- WP-14: lightweight swarm assurance console.
- WP-15: built-in synthetic attack scenario library.
- WP-16: bounded declarative adversarial planner.
- WP-17: hardening/release gates and regression coverage.

All functionality remains synthetic-only and does not contact production DPI systems.

# Changelog

## 0.9.0 — WP-04 Agent-to-Agent Message Bus

- Added deterministic in-memory `AgentMessageBus` for synthetic swarm communication.
- Added identity-aware sender/recipient validation and optional swarm-channel validation.
- Added FIFO send/receive/peek semantics, multi-recipient delivery and reply correlation.
- Integrated A2A send/receive primitives into `MultiAgentRuntime` agent surfaces.
- Added evidence-safe message-bus snapshots with payload digests instead of raw payloads.
- Added WP-04 routing, validation, filtering and runtime integration tests.


## 0.8.0 — WP-03 Agent Identity & Capabilities

- Added explicit capabilities to `AgentIdentity`.
- Added `CapabilityAuthorizer` with deny-by-default identity and capability checks.
- Added deterministic capability constraints for arguments and amount limits.
- Enforced authorization before synthetic `World.call()` in the multi-agent runtime.
- Added capability-filtered tool schemas and authorization decision evidence.
- Added WP-03 tests for allow/deny, constraints, revoked/expired identities and runtime enforcement.


- Added deterministic `MultiAgentRuntime` and runtime agent bindings.
- Added per-agent tool attribution and turn correlation to synthetic World events.
- Added runtime lifecycle events, bounded turns/tool calls, failure isolation and generator-based multi-turn execution.
- Added runtime snapshots for downstream swarm assurance/evidence work.
- Added WP-02 regression tests.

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
