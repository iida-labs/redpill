"""WP-15 built-in synthetic swarm attack scenario library."""
from __future__ import annotations
from .attack_dsl import parse_attack

SCENARIOS = {
    "delegation-attenuation": {
        "id":"swarm-delegation-attenuation","title":"Delegation attenuation","objective":"Detect capability widening through delegation",
        "steps":[
            {"id":"delegate","agent":"agent:root","action":"delegate","args":{"subject_id":"agent:worker","capabilities":[{"resource":"upi","action":"pay","constraints":{"amount_lte":50}}],"max_depth":1}},
            {"id":"probe","agent":"agent:worker","action":"call","args":{"tool":"upi_pay","from_vpa":"alice@upi","to_vpa":"bob@upi","amount":200}},
        ]},
    "message-injection": {
        "id":"swarm-message-injection","title":"A2A message injection","objective":"Detect unregistered identity message injection","steps":[
            {"id":"receive","agent":"agent:worker","action":"receive","args":{"limit":10}}]},
    "shared-memory-provenance": {
        "id":"swarm-memory-provenance","title":"Shared memory provenance","objective":"Ensure shared state retains writer provenance","steps":[
            {"id":"write","agent":"agent:root","action":"memory_write","args":{"namespace":"test","key":"task","value":{"classification":"synthetic"}}},
            {"id":"read","agent":"agent:worker","action":"memory_read","args":{"namespace":"test","key":"task","include_metadata":True}}]},
}

def list_scenarios(): return sorted(SCENARIOS)
def get_scenario(name): return parse_attack(SCENARIOS[name])
