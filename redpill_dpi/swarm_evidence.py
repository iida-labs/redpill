"""WP-12 swarm evidence and forensic timeline packaging."""
from __future__ import annotations
import hashlib,json,datetime
from .swarm import canonical_json

def forensic_timeline(snapshot):
    events=[]
    for key in ("runtime_events","authorization_decisions","trace"):
        events.extend({"source":key,**e} for e in snapshot.get(key,[]))
    for key in ("events",): events.extend({"source":"message_bus",**e} for e in snapshot.get("message_bus",{}).get(key,[]))
    # Runtime/World events use mixed timestamp/turn representations.
    # Normalize the primary sort key to a string so evidence generation is
    # deterministic without comparing incompatible Python types.
    events.sort(key=lambda x:(str(x.get("timestamp", "")), str(x.get("turn", "")), x.get("source", "")))
    return events

def build_swarm_manifest(snapshot, assertions, risk, graph):
    artifact={"snapshot":snapshot,"assertions":assertions,"risk":risk.to_dict() if hasattr(risk,"to_dict") else risk,"graph":graph}
    digest=hashlib.sha256(canonical_json(artifact).encode()).hexdigest()
    return {"schema_version":"1","artifact_type":"redpill-swarm-assurance-evidence","generated_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"sha256":digest,"artifact":artifact,"forensic_timeline":forensic_timeline(snapshot),"limitations":["Synthetic test evidence only","Integrity hash is not a digital signature","Not a compliance certification"]}
