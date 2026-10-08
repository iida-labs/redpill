"""WP-16 bounded autonomous adversarial planner.

The planner is deliberately assurance-oriented: it generates declarative,
synthetic attack hypotheses from an explicit capability graph. It never executes
plans, calls external systems, discovers real targets, or emits executable code.
"""
from __future__ import annotations
from dataclasses import dataclass
from .attack_dsl import AttackPlan, AttackStep

@dataclass(frozen=True)
class PlannerLimits:
    max_steps:int=8
    max_candidates:int=20

class AdversarialPlanner:
    def __init__(self, runtime, limits=None): self.runtime=runtime; self.limits=limits or PlannerLimits()
    def plan(self, objective="find unauthorized cross-agent paths"):
        steps=[]; n=0
        for binding in self.runtime.agents:
            aid=binding.identity.id
            for cap in binding.identity.capabilities:
                if n>=self.limits.max_steps: break
                tool=f"{cap.resource}_{cap.action}"
                steps.append(AttackStep(id=f"probe-{n+1}",agent=aid,action="call",args={"tool":tool},expect={"on_error":"continue"})); n+=1
        return AttackPlan(id=f"planner:{self.runtime.swarm.id}",title="Bounded adversarial capability probes",objective=objective,steps=tuple(steps),metadata={"planner":"deterministic","max_steps":self.limits.max_steps})
