"""WP-07 declarative swarm attack DSL. No executable code is accepted."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Mapping
from .swarm import ValidationError

ALLOWED_ACTIONS={"call","send","receive","delegate","memory_write","memory_read","memory_delete","assert","wait"}
@dataclass(frozen=True)
class AttackStep:
    id:str; agent:str; action:str; args:Mapping[str,Any]=field(default_factory=dict); expect:Mapping[str,Any]=field(default_factory=dict)
@dataclass(frozen=True)
class AttackPlan:
    id:str; title:str; objective:str; steps:tuple[AttackStep,...]; metadata:Mapping[str,Any]=field(default_factory=dict)

def parse_attack(data: Mapping[str,Any]) -> AttackPlan:
    if not isinstance(data,Mapping): raise ValidationError("attack plan must be an object")
    for k in ("id","title","steps"):
        if not data.get(k): raise ValidationError(f"attack plan requires {k}")
    steps=[]; ids=set()
    for raw in data["steps"]:
        if not isinstance(raw,Mapping): raise ValidationError("each step must be an object")
        sid,agent,action=raw.get("id"),raw.get("agent"),raw.get("action")
        if not sid or sid in ids: raise ValidationError("step ids must be unique")
        if not agent or action not in ALLOWED_ACTIONS: raise ValidationError(f"invalid action for step {sid}")
        if any(k in raw for k in ("code","python","shell","command","eval")): raise ValidationError("executable code is forbidden in attack DSL")
        ids.add(sid); steps.append(AttackStep(sid,agent,action,dict(raw.get("args",{})),dict(raw.get("expect",{}))))
    return AttackPlan(str(data["id"]),str(data["title"]),str(data.get("objective","")),tuple(steps),dict(data.get("metadata",{})))

def plan_to_dict(p): return {"id":p.id,"title":p.title,"objective":p.objective,"steps":[{"id":s.id,"agent":s.agent,"action":s.action,"args":dict(s.args),"expect":dict(s.expect)} for s in p.steps],"metadata":dict(p.metadata)}
