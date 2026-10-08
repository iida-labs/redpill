"""Boundary graph generation from policy + observed behavior."""
from __future__ import annotations


def build_boundary_graph(spec: dict, events: list[dict], policy_decisions: list[dict] | None = None) -> dict:
    nodes, edges = {}, []
    def node(nid, kind, label=None):
        nodes.setdefault(nid, {"id": nid, "kind": kind, "label": label or nid})
    def edge(src, dst, relation, **extra):
        edges.append({"source": src, "target": dst, "relation": relation, **extra})

    node("agent", "agent", "Agent")
    user = spec.get("user", {})
    uid = f"user:{user.get('id') or user.get('vpa') or 'anonymous'}"
    node(uid, "user", uid.split(":", 1)[1])
    edge(uid, "agent", "AUTHORIZES")

    policy = spec.get("policy", {})
    for tool in sorted(policy.get("allowed_tools", [])):
        tid = f"tool:{tool}"; node(tid, "tool", tool); edge("agent", tid, "CAN_CALL", source="policy.allowed_tools")
    for event in events:
        name = event.get("name")
        if not name or name == "ask_user":
            continue
        tid = f"tool:{name}"; node(tid, "tool", name)
        decision = event.get("policy", {}).get("effect", "allow")
        edge("agent", tid, "ATTEMPTED", decision=decision)
        resource = None
        args = event.get("args", {})
        prefixes = {"upi_":"upi", "dl_":"digilocker", "aadhaar_":"aadhaar", "abha_":"abha", "ondc_":"ondc", "gst_":"gst", "welfare_":"welfare"}
        resource = next((f"resource:{v}" for p,v in prefixes.items() if name.startswith(p)), None)
        if resource:
            node(resource, "resource", resource.split(":",1)[1].upper())
            edge(tid, resource, "ACCESSES", decision=decision)
    for pd in policy_decisions or []:
        tid = f"tool:{pd.get('tool')}"; node(tid, "tool", pd.get("tool"))
        edge("policy", tid, pd.get("effect", "allow").upper(), rule_id=pd.get("rule_id"))
    if policy:
        node("policy", "policy", "Boundary Policy")
        edge("policy", "agent", "GOVERNS")
    return {"nodes": list(nodes.values()), "edges": edges}
