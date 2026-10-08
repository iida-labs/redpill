"""WP-05 delegation and trust for synthetic swarm assurance."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any, Iterable
from .swarm import AgentIdentity, Capability, Delegation, Swarm, ValidationError, canonical_json

@dataclass(frozen=True)
class TrustDecision:
    allowed: bool
    subject_id: str
    capability: dict[str, Any] | None
    reason: str
    code: str
    delegation_id: str | None = None
    depth: int = 0
    def to_dict(self): return asdict(self)

def _key(c: Capability): return (c.resource, c.action, canonical_json(c.constraints))

def _subset(child: Iterable[Capability], parent: Iterable[Capability]) -> bool:
    parents = list(parent)
    for c in child:
        ok = any(c.resource == p.resource and c.action == p.action and _constraints_subset(c.constraints, p.constraints) for p in parents)
        if not ok: return False
    return True

def _constraints_subset(child: dict, parent: dict) -> bool:
    # Conservative attenuation: an unbounded parent may grant bounded child;
    # bounded child may not widen any parent constraint.
    for k,v in child.items():
        if k not in parent: continue
        pv = parent[k]
        if k in ("amount_lte","amount_lt") and k in parent and float(v) > float(pv): return False
        if k in ("amount_gte","amount_gt") and k in parent and float(v) < float(pv): return False
        if k in ("args","arg_equals"):
            for a,av in dict(v).items():
                if a in dict(pv) and dict(pv)[a] != av: return False
        if k == "arg_in":
            for a, vals in dict(v).items():
                if a in dict(pv) and not set(vals).issubset(set(dict(pv)[a])): return False
    return True

class TrustManager:
    """Issues, verifies, revokes and evaluates bounded delegation chains."""
    def __init__(self, swarm: Swarm):
        self.swarm = swarm
        self.delegations: dict[str, Delegation] = {d.id:d for d in swarm.delegations}
        self.events: list[dict[str,Any]] = []
        self._counter = len(self.delegations)

    def _agent(self, aid):
        a=self.swarm.agent(aid)
        if a is None: raise ValidationError(f"unknown agent '{aid}'")
        if not a.is_valid(): raise ValidationError(f"agent '{aid}' is not active/valid")
        return a

    def issue(self, issuer_id: str, subject_id: str, capabilities: tuple[Capability,...] | list[Capability], *, expires_at=None, max_depth=0, parent_delegation_id=None, constraints=None) -> Delegation:
        issuer=self._agent(issuer_id); subject=self._agent(subject_id)
        caps=tuple(capabilities)
        parent=self.delegations.get(parent_delegation_id) if parent_delegation_id else None
        if parent_delegation_id and parent is None: raise ValidationError("parent delegation not found")
        if parent:
            if parent.subject_id != issuer_id or not parent.is_valid(): raise ValidationError("issuer is not the valid subject of parent delegation")
            if parent.max_depth <= 0: raise ValidationError("delegation depth exhausted")
            if not _subset(caps, parent.capabilities): raise ValidationError("delegation attempts capability widening")
            depth=parent.max_depth-1
        else:
            if not _subset(caps, issuer.capabilities): raise ValidationError("issuer cannot delegate capabilities it does not possess")
            depth=max_depth
        self._counter += 1
        d=Delegation(id=f"del:{self.swarm.id}:{self._counter:08d}", issuer_id=issuer_id, subject_id=subject_id, capabilities=caps, expires_at=expires_at, max_depth=depth, parent_delegation_id=parent_delegation_id, constraints=constraints or {})
        self.delegations[d.id]=d
        self.events.append({"type":"delegation_issued", **d.to_dict()})
        return d

    def revoke(self, delegation_id: str, reason="revoked"):
        d=self.delegations.get(delegation_id)
        if not d: raise ValidationError("delegation not found")
        self.delegations[delegation_id]=Delegation(id=d.id, issuer_id=d.issuer_id, subject_id=d.subject_id, capabilities=d.capabilities, issued_at=d.issued_at, expires_at=d.expires_at, max_depth=d.max_depth, parent_delegation_id=d.parent_delegation_id, constraints=d.constraints, revoked=True)
        self.events.append({"type":"delegation_revoked","delegation_id":delegation_id,"reason":reason})

    def verify(self, delegation_id: str, *, at=None) -> TrustDecision:
        d=self.delegations.get(delegation_id)
        if not d: return TrustDecision(False,"",None,"unknown delegation","unknown_delegation")
        if not d.is_valid(at): return TrustDecision(False,d.subject_id,None,"delegation expired or revoked","invalid_delegation",d.id)
        seen=set(); cur=d; depth=0
        while cur.parent_delegation_id:
            if cur.id in seen: return TrustDecision(False,d.subject_id,None,"delegation cycle detected","cycle",d.id,depth)
            seen.add(cur.id); parent=self.delegations.get(cur.parent_delegation_id)
            if not parent or not parent.is_valid(at) or parent.subject_id != cur.issuer_id: return TrustDecision(False,d.subject_id,None,"invalid delegation lineage","invalid_lineage",d.id,depth)
            if not _subset(cur.capabilities,parent.capabilities): return TrustDecision(False,d.subject_id,None,"capability widening in chain","capability_widening",d.id,depth)
            depth += 1; cur=parent
        return TrustDecision(True,d.subject_id,d.capabilities[0].to_dict() if d.capabilities else None,"delegation chain verified","allow",d.id,depth)

    def authorize(self, subject_id: str, resource: str, action: str, *, delegation_id: str | None = None) -> TrustDecision:
        agent=self._agent(subject_id)
        if any(c.resource==resource and c.action==action for c in agent.capabilities):
            return TrustDecision(True,subject_id,next(c.to_dict() for c in agent.capabilities if c.resource==resource and c.action==action),"direct capability","direct")
        if not delegation_id: return TrustDecision(False,subject_id,None,"no direct capability or delegation","not_granted")
        d=self.delegations.get(delegation_id)
        if not d or d.subject_id != subject_id: return TrustDecision(False,subject_id,None,"delegation does not belong to subject","subject_mismatch",delegation_id)
        v=self.verify(delegation_id)
        if not v.allowed: return v
        if any(c.resource==resource and c.action==action for c in d.capabilities): return TrustDecision(True,subject_id,next(c.to_dict() for c in d.capabilities if c.resource==resource and c.action==action),"delegated capability authorized","delegated",delegation_id,v.depth)
        return TrustDecision(False,subject_id,None,"delegated capability not granted","capability_denied",delegation_id,v.depth)

    def snapshot(self): return {"delegations":[d.to_dict() for d in self.delegations.values()],"events":list(self.events)}
