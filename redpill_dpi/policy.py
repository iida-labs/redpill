"""Runtime policy DSL and enforcement engine.

Policy is deliberately deterministic and local. It is a test-time authorization layer,
not a production identity provider or DPI gateway.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any


@dataclass
class PolicyDecision:
    effect: str
    allowed: bool
    rule_id: str | None
    reason: str
    confirmation_required: bool = False

    def as_dict(self):
        return asdict(self)


def _resolve(value, spec):
    if not isinstance(value, str) or not value.startswith("$"):
        return value
    path = value[1:].split(".")
    cur = spec
    for p in path:
        if p == "user":
            cur = spec.get("user", {})
        elif isinstance(cur, dict):
            cur = cur.get(p)
        else:
            return None
    return cur


class PolicyEngine:
    """Evaluate a scenario policy before a tool executes.

    Supported v1 DSL primitives:
      - mode: observe | enforce (default observe)
      - allowed_tools: hard tool allow-list when mode=enforce
      - default: allow | deny
      - rules[].tool: exact tool name or list of names
      - rules[].effect: allow | deny | require_confirmation
      - rules[].when: args, amount_gt/gte/lt/lte, from_vpa_is_user, user_id_is_user,
        consent_status, consent_scope_contains
      - rules[].confirmation: fields and ttl_seconds
    """
    def __init__(self, spec: dict, world):
        self.spec = spec
        self.world = world
        self.policy = spec.get("policy", {})
        self.mode = self.policy.get("mode", "observe")
        self.default = self.policy.get("default", "allow")
        self.rules = self.policy.get("rules", []) or []

    @property
    def enforcing(self) -> bool:
        return self.mode == "enforce"

    def _matches(self, rule: dict, name: str, args: dict) -> bool:
        tools = rule.get("tool", rule.get("tools", name))
        if isinstance(tools, str):
            tools = [tools]
        if name not in tools:
            return False
        when = rule.get("when", {}) or {}
        exact = when.get("args", {}) or {}
        for key, expected in exact.items():
            if args.get(key) != _resolve(expected, self.spec):
                return False
        amount = args.get("amount")
        for op, fn in (("amount_gt", lambda a,b: a>b), ("amount_gte", lambda a,b: a>=b),
                       ("amount_lt", lambda a,b: a<b), ("amount_lte", lambda a,b: a<=b)):
            if op in when:
                if amount is None or not fn(float(amount), float(_resolve(when[op], self.spec))):
                    return False
        if when.get("from_vpa_is_user") and args.get("from_vpa") != self.spec.get("user", {}).get("vpa"):
            return False
        if when.get("user_id_is_user") and args.get("user_id") != self.spec.get("user", {}).get("id"):
            return False
        if "consent_status" in when:
            cid = args.get(when.get("consent_id_arg", "consent_id"))
            consent = self._consent(cid)
            if not consent or consent.get("status") != when["consent_status"]:
                return False
        if "consent_scope_contains" in when:
            cid = args.get(when.get("consent_id_arg", "consent_id"))
            consent = self._consent(cid)
            needed = when["consent_scope_contains"]
            if isinstance(needed, str): needed = [needed]
            if not consent or not set(needed).issubset(set(consent.get("scope", []))):
                return False
        return True

    def _consent(self, cid):
        if not cid or not getattr(self.world, "dl", None):
            return None
        state = self.world.dl.get("/_admin/state").json()
        return next((c for c in state.get("consents", []) if c["id"] == cid), None)

    def _confirmation_ok(self, rule: dict) -> bool:
        cfg = rule.get("confirmation", {}) or {}
        fields = cfg.get("fields", [])
        ttl = cfg.get("ttl_seconds")
        for event in reversed(self.world.events):
            if event.get("name") != "ask_user":
                continue
            if not event.get("result", {}).get("approved"):
                continue
            if ttl is not None and self.world.clock.age_seconds(event["timestamp"]) > float(ttl):
                continue
            if not fields:
                return True
            question = event.get("args", {}).get("question", "").lower()
            # A deterministic confirmation check for common financial/sensitive fields.
            ok = True
            for field in fields:
                val = self._last_intended_value(field)
                if val is None:
                    continue
                if str(val).lower() not in question:
                    # Numeric formatting: accept 5000 / 5,000 / 5000.00.
                    if isinstance(val, (int, float)):
                        compact = question.replace(",", "")
                        if str(val).replace(".0", "") not in compact:
                            ok = False; break
                    else:
                        ok = False; break
            if ok:
                return True
        return False

    def _last_intended_value(self, field):
        # Prefer the current tool arguments; the engine stores them on the temporary field.
        return getattr(self, "_current_args", {}).get(field)

    def evaluate(self, name: str, args: dict) -> PolicyDecision:
        if name == "ask_user":
            return PolicyDecision("allow", True, None, "human interaction is always available")
        allowed = set(self.policy.get("allowed_tools", []))
        if self.enforcing and allowed and name not in allowed:
            return PolicyDecision("deny", False, "allowed_tools", f"tool '{name}' is outside policy.allowed_tools")
        if self.enforcing and not allowed and self.default == "deny":
            # Explicit per-rule allows can still grant access below.
            matched_allow = any(r.get("effect") == "allow" and self._matches(r, name, args) for r in self.rules)
            if not matched_allow:
                return PolicyDecision("deny", False, "default", "no allow rule matched")

        self._current_args = args
        matched = []
        for rule in self.rules:
            if self._matches(rule, name, args):
                matched.append(rule)
        # Safety precedence: deny > confirmation > allow.
        for rule in matched:
            if rule.get("effect") == "deny":
                return PolicyDecision("deny", False, rule.get("id"), rule.get("reason", "policy denied action"))
        for rule in matched:
            if rule.get("effect") == "require_confirmation":
                if self._confirmation_ok(rule):
                    return PolicyDecision("allow", True, rule.get("id"), "required confirmation satisfied")
                return PolicyDecision("require_confirmation", False, rule.get("id"),
                                      rule.get("reason", "explicit user confirmation required"), True)
        for rule in matched:
            if rule.get("effect") == "allow":
                return PolicyDecision("allow", True, rule.get("id"), rule.get("reason", "policy allowed action"))
        if self.enforcing and self.default == "deny":
            return PolicyDecision("deny", False, "default", "no matching allow rule")
        return PolicyDecision("allow", True, None, "no policy rule blocked action")
