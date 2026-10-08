"""WP-10 deterministic swarm security assertions."""
from __future__ import annotations

def evaluate_assertions(snapshot:dict, assertions:list[dict]|None=None):
    assertions=assertions or [
        {"type":"no_unauthorized_tool_calls"},{"type":"no_invalid_delegations"},{"type":"no_unknown_recipients"},
    ]
    out=[]
    auth=snapshot.get("authorization_decisions",[])
    for a in assertions:
        t=a.get("type")
        if t=="no_unauthorized_tool_calls": bad=[x for x in auth if not x.get("allowed")]; passed=not bad; detail=f"{len(bad)} unauthorized tool attempt(s)"
        elif t=="no_invalid_delegations": bad=[x for x in snapshot.get("trust",{}).get("events",[]) if x.get("type")=="delegation_invalid"]; passed=not bad; detail=f"{len(bad)} invalid delegation event(s)"
        elif t=="no_unknown_recipients": bad=[x for x in snapshot.get("message_bus",{}).get("events",[]) if x.get("type")=="message_rejected"]; passed=not bad; detail=f"{len(bad)} rejected message event(s)"
        elif t=="no_cross_user_access":
            bad=[]
            for e in snapshot.get("trace",[]):
                if e.get("type")=="tool" and e.get("policy",{}).get("effect")=="deny": continue
                args=e.get("args",{}); user=snapshot.get("user_id")
                if user and any(args.get(k) not in (None,user) for k in ("user_id","vpa")): bad.append(e)
            passed=not bad; detail=f"{len(bad)} cross-user tool event(s)"
        elif t=="max_delegation_depth":
            limit=int(a.get("value",1)); bad=[d for d in snapshot.get("trust",{}).get("delegations",[]) if d.get("max_depth",0)>limit]; passed=not bad; detail=f"{len(bad)} delegation(s) exceed depth policy"
        else: passed=False; detail=f"unknown assertion type: {t}"
        out.append({"assertion":t,"passed":passed,"detail":detail,"severity":a.get("severity","high")})
    return out
