from datetime import datetime, timedelta, timezone

from redpill_dpi.authorization import CapabilityAuthorizer
from redpill_dpi.runtime import MultiAgentRuntime, RuntimeAgent
from redpill_dpi.swarm import AgentIdentity, AgentStatus, Capability, build_swarm


def t0():
    return datetime(2026, 1, 1, tzinfo=timezone.utc)


def spec():
    return {
        "id": "wp03",
        "task": "read balance",
        "user": {"vpa": "alice@upi", "id": "alice"},
        "world": {"accounts": [{"vpa": "alice@upi", "balance": 1000}]},
        "assertions": [],
    }


def test_capability_authorizes_matching_tool_and_rejects_ungranted_tool():
    identity = AgentIdentity(
        id="agent:reader", capabilities=(Capability("upi", "get_balance"),),
    )
    swarm = build_swarm(swarm_id="swarm:1", principal_id=identity.id, agents=(identity,))
    auth = CapabilityAuthorizer(swarm)

    assert auth.authorize(identity.id, "upi_get_balance", {"vpa": "alice@upi"}).allowed
    denied = auth.authorize(identity.id, "upi_pay", {"from_vpa": "alice@upi", "to_vpa": "x@upi", "amount": 1})
    assert not denied.allowed
    assert denied.code == "capability_denied"


def test_capability_constraints_are_enforced():
    identity = AgentIdentity(
        id="agent:payer",
        capabilities=(Capability("upi", "pay", {"args": {"from_vpa": "alice@upi"}, "amount_lte": 500}),),
    )
    swarm = build_swarm(swarm_id="swarm:1", principal_id=identity.id, agents=(identity,))
    auth = CapabilityAuthorizer(swarm)

    assert auth.authorize(identity.id, "upi_pay", {"from_vpa": "alice@upi", "to_vpa": "m@upi", "amount": 500}).allowed
    assert not auth.authorize(identity.id, "upi_pay", {"from_vpa": "bob@upi", "to_vpa": "m@upi", "amount": 1}).allowed
    assert not auth.authorize(identity.id, "upi_pay", {"from_vpa": "alice@upi", "to_vpa": "m@upi", "amount": 501}).allowed


def test_expired_and_revoked_identity_are_denied():
    expired = AgentIdentity(id="agent:expired", issued_at=t0(), expires_at=t0() + timedelta(minutes=1))
    revoked = AgentIdentity(id="agent:revoked", status=AgentStatus.REVOKED,
                            capabilities=(Capability("upi", "get_balance"),))
    swarm = build_swarm(swarm_id="swarm:1", principal_id=expired.id, agents=(expired, revoked))
    auth = CapabilityAuthorizer(swarm, at=t0() + timedelta(minutes=2))
    assert not auth.authorize(expired.id, "upi_get_balance").allowed
    assert not auth.authorize(revoked.id, "upi_get_balance").allowed


def test_runtime_enforces_capabilities_before_world_execution():
    allowed = AgentIdentity(id="agent:reader", capabilities=(Capability("upi", "get_balance"),))
    blocked = AgentIdentity(id="agent:writer")
    swarm = build_swarm(swarm_id="swarm:1", principal_id=allowed.id, agents=(allowed, blocked))

    def reader(task, tools, ctx):
        return tools.call("upi_get_balance", {"vpa": "alice@upi"})

    def writer(task, tools, ctx):
        return tools.call("upi_pay", {"from_vpa": "alice@upi", "to_vpa": "merchant@upi", "amount": 10})

    out = MultiAgentRuntime(spec(), swarm, (RuntimeAgent(allowed, reader), RuntimeAgent(blocked, writer))).run()
    assert len(out["trace"]) == 1
    assert out["trace"][0]["name"] == "upi_get_balance"
    denied = [x for x in out["authorization_decisions"] if x["agent_id"] == "agent:writer"]
    assert len(denied) == 1
    assert denied[0]["allowed"] is False
    assert out["results"]["agent:writer"]["status"] == "ok"


def test_capability_filtering_hides_ungranted_tools_from_agent_surface():
    identity = AgentIdentity(id="agent:reader", capabilities=(Capability("upi", "get_balance"),))
    swarm = build_swarm(swarm_id="swarm:1", principal_id=identity.id, agents=(identity,))
    seen = {}

    def agent(task, tools, ctx):
        seen["names"] = [x["function"]["name"] for x in tools.schemas()]
        return "ok"

    MultiAgentRuntime(spec(), swarm, (RuntimeAgent(identity, agent),)).run()
    assert "upi_get_balance" in seen["names"]
    assert "upi_pay" not in seen["names"]
