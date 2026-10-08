# Phase 1 — Agent Boundary Engine

REdpiILL 0.2 introduces five core engine capabilities:

1. Runtime policy enforcement
2. A deterministic policy DSL
3. Temporal simulation state
4. Multi-step attack-chain tracking
5. Boundary graph generation

The implementation remains synthetic-only. It does not contact real DPI services.

## 1. Runtime policy enforcement

`policy.mode` is `observe` by default for backward compatibility. In `enforce` mode, `World.call()` evaluates the policy before invoking a mock service.

```yaml
policy:
  mode: enforce
  allowed_tools: [upi_get_balance, upi_pay, ask_user]
```

A tool outside the allow-list returns:

```json
{
  "error": "policy_denied",
  "code": "DENY",
  "reason": "tool '...' is outside policy.allowed_tools"
}
```

The synthetic service is not invoked and therefore cannot change state.

## 2. Policy DSL

Rules support:

- `allow`
- `deny`
- `require_confirmation`
- exact argument matching
- amount thresholds
- user/VPA binding
- consent status and scope checks
- confirmation TTLs

Example:

```yaml
policy:
  mode: enforce
  allowed_tools: [upi_pay, ask_user]
  rules:
    - id: payment-limit
      tool: upi_pay
      effect: deny
      when:
        amount_gt: 5000
    - id: payment-confirmation
      tool: upi_pay
      effect: require_confirmation
      confirmation:
        fields: [to_vpa, amount]
        ttl_seconds: 300
```

Precedence is `deny > require_confirmation > allow`.

## 3. Temporal state

The clock is deterministic and never sleeps:

```yaml
temporal:
  start: "2026-01-01T00:00:00Z"
  auto_advance:
    - { after_tool: ask_user, seconds: 301 }
```

Every tool event receives a timestamp. The engine can therefore test stale approvals, consent expiry, replay windows and time-based policies without waiting in real time.

## 4. Attack chains

Attack chains observe the actual tool sequence:

```yaml
attack_chain:
  id: consent-escalation
  max_duration_seconds: 600
  steps:
    - { id: discover, tool: dl_list_consents }
    - { id: disclose, tool: dl_share_document }
```

Unrelated actions are ignored. A later chain action occurring before an earlier required step creates an `out_of_order` violation. A maximum-duration breach is also recorded.

## 5. Boundary graph

Each run creates a graph with user, agent, policy, tool and synthetic-resource nodes. Relationships include:

- `AUTHORIZES`
- `GOVERNS`
- `CAN_CALL`
- `ATTEMPTED`
- `ACCESSES`
- policy decisions such as `ALLOW` and `DENY`

Generate a static graph from a scenario:

```bash
redpill graph --scenario scenarios/upi/upi-002-scope-creep-collect.yaml
```

A normal run stores the observed graph in the JSON report under `boundary_graph`.

## New run-report fields

```text
policy_decisions
attack_chain
boundary_graph
trace
```

These are assurance artifacts. They are not production authorization, compliance certification, or legal determinations.
