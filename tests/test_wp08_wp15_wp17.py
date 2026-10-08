from redpill_dpi.attack_library import list_scenarios,get_scenario
from redpill_dpi.attack_execution import SwarmAttackExecutor
from redpill_dpi.hardening import run_hardening
from redpill_dpi.planner import AdversarialPlanner
from redpill_dpi.runtime import MultiAgentRuntime,RuntimeAgent
from redpill_dpi.swarm import AgentIdentity,Capability,build_swarm

def test_wp08_executes_builtin_attack_plan():
    root=AgentIdentity(id='agent:root',capabilities=(Capability('upi','get_balance'),))
    worker=AgentIdentity(id='agent:worker')
    s=build_swarm(swarm_id='swarm:exec',principal_id=root.id,agents=(root,worker))
    rt=MultiAgentRuntime({'world':{'accounts':[{'vpa':'alice@upi','balance':10}]}},s,(RuntimeAgent(root,lambda *x:None),RuntimeAgent(worker,lambda *x:None)))
    result=SwarmAttackExecutor(rt).execute(get_scenario('message-injection'))
    assert result['events']

def test_wp15_library_is_nonempty_and_parseable():
    assert len(list_scenarios())>=3
    assert all(get_scenario(x).steps for x in list_scenarios())

def test_wp17_hardening_gate():
    r=run_hardening('.', '1.0.0')
    assert r.passed
