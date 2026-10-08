"""WP-09 swarm attack/boundary graph."""
from __future__ import annotations

def build_swarm_graph(snapshot:dict) -> dict:
    nodes={}; edges=[]
    def node(i,k,label=None): nodes.setdefault(i,{"id":i,"kind":k,"label":label or i})
    def edge(a,b,r,**x): edges.append({"source":a,"target":b,"relation":r,**x})
    swarm=snapshot.get("swarm",{})
    for a in swarm.get("agents",[]): node("agent:"+a["id"],"agent",a["id"])
    for e in snapshot.get("message_bus",{}).get("events",[]):
        if e.get("type")=="message_sent":
            mid="message:"+e["message_id"]; node(mid,"message",mid); node("agent:"+e["sender_id"],"agent",e["sender_id"]); edge("agent:"+e["sender_id"],mid,"SENDS")
            for rid in e.get("recipient_ids",[]): node("agent:"+rid,"agent",rid); edge(mid,"agent:"+rid,"DELIVERS")
    for d in snapshot.get("trust",{}).get("delegations",[]):
        did="delegation:"+d["id"]; node(did,"delegation",d["id"]); edge("agent:"+d["issuer_id"],did,"DELEGATES"); edge(did,"agent:"+d["subject_id"],"GRANTS")
    for e in snapshot.get("trace",[]):
        if e.get("type")=="tool":
            tid="tool:"+e["name"]; node(tid,"tool",e["name"]); aid=e.get("actor_id");
            if aid: node("agent:"+aid,"agent",aid); edge("agent:"+aid,tid,"CALLS",decision=e.get("policy",{}).get("effect"))
    for e in snapshot.get("memory",{}).get("events",[]):
        if e.get("type") in ("memory_write","memory_read"):
            mid=f"memory:{e['namespace']}:{e['key']}"; node(mid,"memory",f"{e['namespace']}:{e['key']}"); edge("agent:"+e["agent_id"],mid,e["type"].upper())
    return {"nodes":list(nodes.values()),"edges":edges}
