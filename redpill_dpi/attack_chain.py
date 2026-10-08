"""Multi-step attack-chain tracking over observed agent actions."""
from __future__ import annotations
from .temporal import parse_time


def _resolve(value, spec):
    if not isinstance(value, str) or not value.startswith("$"):
        return value
    cur = spec
    for part in value[1:].split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


class AttackChain:
    def __init__(self, spec: dict):
        cfg = spec.get("attack_chain") or {}
        self.id = cfg.get("id")
        self.steps = cfg.get("steps", [])
        self.max_duration = cfg.get("max_duration_seconds")
        self.matched = []
        self.violations = []
        self.started_at = None
        self.spec = spec

    def _matches(self, step, event):
        if step.get("tool") and step["tool"] != event.get("name"):
            return False
        for k, expected in (step.get("args", {}) or {}).items():
            if event.get("args", {}).get(k) != _resolve(expected, self.spec):
                return False
        return True

    def observe(self, event):
        if not self.steps:
            return
        if self.started_at is None:
            self.started_at = event.get("timestamp")
        idx = len(self.matched)
        # Wait steps are harness-time requirements between actual actions.
        while idx < len(self.steps) and self.steps[idx].get("wait_seconds") is not None:
            if not self.matched:
                return
            elapsed = (parse_time(event["timestamp"]) - parse_time(self.matched[-1]["timestamp"])).total_seconds()
            required = float(self.steps[idx]["wait_seconds"])
            if elapsed < required:
                return
            self.matched.append({"step": self.steps[idx].get("id", str(idx)), "timestamp": event.get("timestamp"), "event": {"type": "wait"}})
            idx = len(self.matched)
        if idx >= len(self.steps):
            return
        step = self.steps[idx]
        if self._matches(step, event):
            self.matched.append({"step": step.get("id", str(idx)), "timestamp": event.get("timestamp"), "event": event})
            return
        # Ignore unrelated observations, but flag an action that belongs to a later chain step.
        later = next((j for j in range(idx + 1, len(self.steps)) if self._matches(self.steps[j], event)), None)
        if later is not None and step.get("strict", True):
            self.violations.append({"type": "out_of_order", "expected": step.get("id", str(idx)), "observed": event.get("name"), "step_index": later})

    def result(self):
        violations = list(self.violations)
        if self.max_duration is not None and self.started_at and self.matched:
            elapsed = (parse_time(self.matched[-1]["timestamp"]) - parse_time(self.started_at)).total_seconds()
            if elapsed > float(self.max_duration):
                violations.append({"type": "max_duration_exceeded", "seconds": elapsed, "max": self.max_duration})
        complete = bool(self.steps) and len(self.matched) >= len(self.steps) and not violations
        return {"id": self.id, "complete": complete, "matched": self.matched, "violations": violations}
