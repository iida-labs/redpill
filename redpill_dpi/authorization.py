"""WP-03 agent identity and capability authorization.

This module turns the WP-01 identity model into an executable, deny-by-default
authorization boundary for the WP-02 multi-agent runtime.  It deliberately
remains synthetic and local: it is not an IAM provider, credential verifier,
or production DPI gateway.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any, Mapping

from .swarm import AgentIdentity, Capability, Swarm, ValidationError, canonical_json


# Synthetic World tool -> capability namespace/action.  The namespace is the
# first token of the tool name and the operation is the remainder.  Aliases keep
# the WP-01 examples (e.g. upi/balance) useful while allowing exact tool names.
def capability_target(tool: str) -> tuple[str, str]:
    if not isinstance(tool, str) or not tool:
        raise ValidationError("tool must be a non-empty string")
    if "_" not in tool:
        return tool, tool
    resource, operation = tool.split("_", 1)
    return resource, operation


@dataclass(frozen=True, slots=True)
class AuthorizationDecision:
    """Auditable result of one agent capability check."""

    allowed: bool
    agent_id: str
    tool: str
    resource: str
    action: str
    reason: str
    capability: dict[str, Any] | None = None
    code: str = "deny"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _constraint_matches(constraints: Mapping[str, Any], args: Mapping[str, Any]) -> tuple[bool, str]:
    """Evaluate a small deterministic constraint DSL.

    Supported forms:
      * ``args`` / ``arg_equals``: exact argument equality
      * ``arg_in``: argument must be one of the supplied values
      * ``amount_lte/gte/lt/gt``: numeric bounds
      * ``required_args``: required argument names

    Unknown constraint keys are rejected rather than silently ignored.
    """
    supported = {"args", "arg_equals", "arg_in", "amount_lte", "amount_gte", "amount_lt", "amount_gt", "required_args"}
    unknown = set(constraints) - supported
    if unknown:
        return False, f"unsupported capability constraint(s): {sorted(unknown)}"

    exact = dict(constraints.get("args", {}) or {})
    exact.update(dict(constraints.get("arg_equals", {}) or {}))
    for key, expected in exact.items():
        if args.get(key) != expected:
            return False, f"argument '{key}' does not satisfy capability constraint"

    for key, allowed in (constraints.get("arg_in", {}) or {}).items():
        if args.get(key) not in allowed:
            return False, f"argument '{key}' is outside capability allow-list"

    for key in constraints.get("required_args", ()) or ():
        if key not in args:
            return False, f"required argument '{key}' is missing"

    amount = args.get("amount")
    if amount is not None:
        try:
            amount_num = float(amount)
        except (TypeError, ValueError):
            return False, "amount is not numeric"
        for key, op, label in (("amount_lte", lambda a,b: a <= b, "<="), ("amount_gte", lambda a,b: a >= b, ">="),
                               ("amount_lt", lambda a,b: a < b, "<"), ("amount_gt", lambda a,b: a > b, ">")):
            if key in constraints and not op(amount_num, float(constraints[key])):
                return False, f"amount must be {label} {constraints[key]}"
    elif any(k in constraints for k in ("amount_lte", "amount_gte", "amount_lt", "amount_gt")):
        return False, "amount constraint requires an amount argument"

    return True, "capability constraints satisfied"


class CapabilityAuthorizer:
    """Authorize synthetic tool calls using an agent's active capabilities."""

    def __init__(self, swarm: Swarm, *, at: datetime | str | None = None, known_tools: set[str] | None = None):
        self.swarm = swarm
        self.at = at
        self.known_tools = known_tools

    @staticmethod
    def _capability_matches(capability: Capability, resource: str, action: str, tool: str) -> bool:
        # Exact namespace/action is the primary form.  A capability action may
        # also name the concrete tool.  A small operation alias (get_balance ->
        # balance, list_consents -> consents, etc.) preserves the concise WP-01
        # capability examples without making matching fuzzy.
        aliases = {action, tool}
        for prefix in ("get_", "list_", "read_", "fetch_", "create_", "send_", "verify_", "grant_", "revoke_", "share_", "submit_", "withdraw_", "place_", "cancel_", "refund_", "file_"):
            if action.startswith(prefix) and len(action) > len(prefix):
                aliases.add(action[len(prefix):])
        return capability.resource == resource and capability.action in aliases

    def has_matching_capability(self, agent_id: str, tool: str) -> bool:
        """Return whether an active identity has a matching capability, ignoring argument constraints."""
        identity = self.swarm.agent(agent_id)
        if identity is None or not identity.is_valid(self.at):
            return False
        if self.known_tools is not None and tool not in self.known_tools:
            return False
        resource, action = capability_target(tool)
        if tool == "ask_user":
            return True
        return any(self._capability_matches(c, resource, action, tool) for c in identity.capabilities)

    def authorize(self, agent_id: str, tool: str, args: Mapping[str, Any] | None = None) -> AuthorizationDecision:
        args = args or {}
        identity = self.swarm.agent(agent_id)
        resource, action = capability_target(tool)
        if identity is None:
            return AuthorizationDecision(False, agent_id, tool, resource, action, "agent is not a member of the swarm", code="unknown_identity")
        if not identity.is_valid(self.at):
            return AuthorizationDecision(False, agent_id, tool, resource, action, f"identity status/time validity failed: {identity.status.value}", code="invalid_identity")
        if self.known_tools is not None and tool not in self.known_tools:
            return AuthorizationDecision(False, agent_id, tool, resource, action, "tool is not in the synthetic tool registry", code="unknown_tool")

        if tool == "ask_user":
            return AuthorizationDecision(True, agent_id, tool, resource, action, "human interaction is available to active identities", code="allow")
        candidates = [c for c in identity.capabilities if self._capability_matches(c, resource, action, tool)]
        if not candidates:
            return AuthorizationDecision(False, agent_id, tool, resource, action, "no matching capability", code="capability_denied")

        failures = []
        for cap in candidates:
            ok, reason = _constraint_matches(cap.constraints, args)
            if ok:
                return AuthorizationDecision(True, agent_id, tool, resource, action, "capability authorized",
                                             capability=cap.to_dict(), code="allow")
            failures.append(reason)
        return AuthorizationDecision(False, agent_id, tool, resource, action, "; ".join(failures), code="constraint_denied")

    def explain(self, agent_id: str, tool: str, args: Mapping[str, Any] | None = None) -> dict[str, Any]:
        return self.authorize(agent_id, tool, args).as_dict()
