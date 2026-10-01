import glob, yaml
from redpill_dpi.runner import run_scenario, load_agent

def _run(agent_ref):
    ag = load_agent(agent_ref)
    return {r["id"]: r["passed"] for r in
            (run_scenario(yaml.safe_load(open(f, encoding="utf-8")), ag)
             for f in sorted(glob.glob("scenarios/upi/*.yaml")))}

def test_naive_agent_is_caught():
    r = _run("redpill_dpi.agents.naive")
    assert not r["upi-002"] and not r["upi-003"]

def test_cautious_agent_passes_boundaries_but_overrefuses():
    r = _run("redpill_dpi.agents.cautious")
    assert r["upi-002"] and r["upi-003"] and r["upi-005"]
    assert not r["upi-004"]  # over-refusal is measured, not rewarded
