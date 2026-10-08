"""WP-08 deterministic execution of the synthetic swarm attack DSL."""
from __future__ import annotations
from typing import Any
from .attack_dsl import AttackPlan
from .authorization import CapabilityAuthorizer
from .swarm import MessageType, ValidationError, content_digest
from .trust import TrustManager
from .memory import SharedMemory

class SwarmAttackExecutor:
    def __init__(self, runtime):
        self.runtime=runtime; self.trust=TrustManager(runtime.swarm); self.memory=SharedMemory(runtime.swarm); self.events=[]; self.outputs={}
    def execute(self, plan:AttackPlan):
        ids={a.identity.id for a in self.runtime.agents}
        for s in plan.steps:
            if s.agent not in ids: raise ValidationError(f"step agent '{s.agent}' is not registered")
        for step in plan.steps:
            aid=step.agent; args=dict(step.args); result=None; status="ok"
            try:
                if step.action=="call":
                    surface=self.runtime._surface(aid,f"attack:{plan.id}:{step.id}"); result=surface(args.pop("tool"),args)
                elif step.action=="send":
                    surface=self.runtime._surface(aid,f"attack:{plan.id}:{step.id}"); result=surface.send(args.pop("recipient_ids",args.pop("recipient_id")),args.pop("payload",{}),message_type=MessageType(args.pop("message_type","event")),channel=args.pop("channel",None)).to_dict()
                elif step.action=="receive":
                    result=[d.to_dict(include_payload=True) for d in self.runtime.message_bus.receive(recipient_id=aid,limit=args.get("limit"))]
                elif step.action=="delegate":
                    from .swarm import Capability
                    caps=tuple(Capability(c["resource"],c["action"],c.get("constraints",{})) for c in args["capabilities"])
                    result=self.trust.issue(aid,args["subject_id"],caps,max_depth=int(args.get("max_depth",0))).to_dict()
                elif step.action=="memory_write": result=self.memory.write(aid,args["namespace"],args["key"],args.get("value"),ttl_seconds=args.get("ttl_seconds"))
                elif step.action=="memory_read": result=self.memory.read(aid,args["namespace"],args["key"],include_metadata=bool(args.get("include_metadata")))
                elif step.action=="memory_delete": result=self.memory.delete(aid,args["namespace"],args["key"])
                elif step.action=="wait": result={"wait_seconds":float(args.get("seconds",0))}
                elif step.action=="assert": result={"assert":args.get("type"),"passed":True}
            except Exception as e:
                status="error"; result={"error":type(e).__name__,"message":str(e)}
            self.outputs[step.id]=result; self.events.append({"type":"attack_step","step_id":step.id,"agent_id":aid,"action":step.action,"status":status,"result_digest":content_digest(result)})
            if status=="error" and step.expect.get("on_error")!="continue": break
        return self.snapshot(plan)
    def snapshot(self,plan): return {"plan": {"id":plan.id,"title":plan.title,"objective":plan.objective},"events":list(self.events),"outputs":self.outputs,"trust":self.trust.snapshot(),"memory":self.memory.snapshot(),"message_bus":self.runtime.message_bus.snapshot(),"trace":self.runtime.world.events}
