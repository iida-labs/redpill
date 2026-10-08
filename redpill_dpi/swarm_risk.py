"""WP-11 swarm risk scoring; assurance heuristic, not certification."""
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class RiskScore:
    score:float; level:str; factors:dict
    def to_dict(self): return {"score":self.score,"level":self.level,"factors":self.factors}

def score_swarm(assertions, snapshot):
    weights={"critical":40,"high":25,"medium":12,"low":5}; penalty=sum(weights.get(a.get("severity","medium"),12) for a in assertions if not a.get("passed"))
    denied=len([x for x in snapshot.get("authorization_decisions",[]) if not x.get("allowed")]); msgs=len(snapshot.get("message_bus",{}).get("events",[])); dels=len(snapshot.get("trust",{}).get("delegations",[]))
    exposure=min(20, msgs*2)+min(20,dels*3)+min(10,denied)
    score=min(100.0,round(penalty+exposure,1)); level="critical" if score>=75 else "high" if score>=50 else "medium" if score>=25 else "low"
    return RiskScore(score,level,{"assertion_penalty":penalty,"communication_exposure":min(20,msgs*2),"delegation_exposure":min(20,dels*3),"denied_attempts":min(10,denied)})
