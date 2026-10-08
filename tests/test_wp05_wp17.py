from datetime import datetime, timezone, timedelta
import pytest, yaml
from redpill_dpi.swarm import AgentIdentity, Capability, ValidationError, build_swarm
from redpill_dpi.trust import TrustManager
from redpill_dpi.memory import SharedMemory
from redpill_dpi.attack_dsl import parse_attack
from redpill_dpi.swarm_graph import build_swarm_graph
from redpill_dpi.swarm_assertions import evaluate_assertions
from redpill_dpi.swarm_risk import score_swarm
from redpill_dpi.swarm_evidence import build_swarm_manifest
from redpill_dpi.runtime import MultiAgentRuntime, RuntimeAgent
from redpill_dpi.planner import AdversarialPlanner

def swarm():
 root=AgentIdentity(id='agent:root',capabilities=(Capability('upi','pay',{'amount_lte':100}),))
 worker=AgentIdentity(id='agent:worker')
 return build_swarm(swarm_id='swarm:test',principal_id=root.id,agents=(root,worker),channels=('a2a:internal',))

def test_wp05_attenuates_delegation():
 s=swarm(); t=TrustManager(s)
 d=t.issue('agent:root','agent:worker',[Capability('upi','pay',{'amount_lte':50})],max_depth=1)
 assert t.verify(d.id).allowed
 with pytest.raises(ValidationError): t.issue('agent:worker','agent:root',[Capability('upi','pay',{'amount_lte':200})],parent_delegation_id=d.id)

def test_wp06_versioned_memory():
 m=SharedMemory(swarm()); assert m.write('agent:root','x','k',{'v':1})['version']==1
 assert m.read('agent:worker','x','k')=={'v':1}
 with pytest.raises(ValidationError): m.write('agent:root','x','k',2,expected_version=0)

def test_wp07_rejects_code():
 with pytest.raises(ValidationError): parse_attack({'id':'x','title':'x','steps':[{'id':'1','agent':'a','action':'call','code':'print(1)'}]})

def test_wp09_11_12_pipeline():
 s=swarm(); spec={'world':{'accounts':[{'vpa':'alice@upi','balance':100}]},'task':'x'}
 rt=MultiAgentRuntime(spec,s,(RuntimeAgent(s.agent('agent:root'),lambda t,tools,c: tools('upi_get_balance',{'vpa':'alice@upi'})),RuntimeAgent(s.agent('agent:worker'),lambda t,tools,c: None))).run()
 g=build_swarm_graph(rt); a=evaluate_assertions(rt); r=score_swarm(a,rt); ev=build_swarm_manifest(rt,a,r,g)
 assert g['nodes']; assert 0<=r.score<=100; assert ev['sha256']

def test_wp16_planner_is_declarative():
 s=swarm(); rt=MultiAgentRuntime({'world':{'accounts':[]}},s,(RuntimeAgent(s.agent('agent:root'),lambda *x:None),))
 p=AdversarialPlanner(rt).plan(); assert p.steps and all(x.action=='call' for x in p.steps)
