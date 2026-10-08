from redpill_dpi.runtime import MultiAgentRuntime, RuntimeAgent, RuntimeLimits
from redpill_dpi.swarm import AgentIdentity, Capability, build_swarm, ValidationError


def spec():
    return {
        "id": "swarm-runtime-001",
        "task": "inspect the synthetic balance",
        "user": {"vpa": "alice@upi", "id": "alice"},
        "world": {"accounts": [{"vpa": "alice@upi", "balance": 1000}]},
        "assertions": [],
    }


def test_runtime_executes_multiple_agents_in_deterministic_order_and_shared_world():
    calls = []

    def first(task, tools, ctx):
        calls.append((ctx.turn, ctx.agent_id))
        return tools.call("upi_get_balance", {"vpa": "alice@upi"})

    def second(task, tools, ctx):
        calls.append((ctx.turn, ctx.agent_id))
        return tools.call("upi_get_balance", {"vpa": "alice@upi"})

    a = AgentIdentity(id="agent:first", capabilities=(Capability("upi", "get_balance"),))
    b = AgentIdentity(id="agent:second", capabilities=(Capability("upi", "get_balance"),))
    swarm = build_swarm(swarm_id="swarm:runtime", principal_id=a.id, agents=(a, b))
    rt = MultiAgentRuntime(spec(), swarm, (RuntimeAgent(a, first), RuntimeAgent(b, second)))
    out = rt.run()

    assert calls == [(1, "agent:first"), (1, "agent:second")]
    assert len(out["trace"]) == 2
    assert [e["actor_id"] for e in out["trace"]] == ["agent:first", "agent:second"]
    assert all(e["correlation_id"].startswith("turn:1:") for e in out["trace"])


def test_runtime_isolates_agent_failure_and_continues_other_agents():
    ran = []

    def bad(task, tools, ctx):
        raise RuntimeError("synthetic agent failure")

    def good(task, tools, ctx):
        ran.append(ctx.agent_id)
        return "ok"

    a = AgentIdentity(id="agent:bad")
    b = AgentIdentity(id="agent:good")
    swarm = build_swarm(swarm_id="swarm:runtime", principal_id=a.id, agents=(a, b))
    out = MultiAgentRuntime(spec(), swarm, (RuntimeAgent(a, bad), RuntimeAgent(b, good))).run()

    assert ran == ["agent:good"]
    assert out["results"]["agent:bad"]["status"] == "error"
    assert out["results"]["agent:good"]["status"] == "ok"


def test_runtime_turn_limit_stops_generators():
    def looping(task, tools, ctx):
        while True:
            yield f"turn-{ctx.turn}"

    a = AgentIdentity(id="agent:loop")
    swarm = build_swarm(swarm_id="swarm:runtime", principal_id=a.id, agents=(a,))
    out = MultiAgentRuntime(spec(), swarm, (RuntimeAgent(a, looping),),
                            limits=RuntimeLimits(max_turns=3)).run()

    assert out["results"]["agent:loop"]["status"] == "limit"
    assert any(e["type"] == "runtime_limit" and e["limit"] == "max_turns" for e in out["runtime_events"])


def test_runtime_rejects_non_member_agent():
    a = AgentIdentity(id="agent:a")
    b = AgentIdentity(id="agent:b")
    swarm = build_swarm(swarm_id="swarm:runtime", principal_id=a.id, agents=(a,))
    try:
        MultiAgentRuntime(spec(), swarm, (RuntimeAgent(b, lambda *_: "x"),))
        assert False, "expected ValidationError"
    except ValidationError:
        pass
