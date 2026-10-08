from datetime import datetime, timedelta, timezone

import pytest

from redpill_dpi.message_bus import AgentMessageBus
from redpill_dpi.runtime import MultiAgentRuntime, RuntimeAgent
from redpill_dpi.swarm import AgentIdentity, AgentStatus, MessageType, ValidationError, build_swarm


def t0():
    return datetime(2026, 1, 1, tzinfo=timezone.utc)


def swarm():
    root = AgentIdentity(id="agent:root")
    worker = AgentIdentity(id="agent:worker")
    reviewer = AgentIdentity(id="agent:reviewer")
    return build_swarm(
        swarm_id="swarm:bus", principal_id=root.id,
        agents=(root, worker, reviewer), channels=("a2a:internal",),
    )


def test_bus_routes_message_to_recipient_and_preserves_provenance():
    s = swarm()
    bus = AgentMessageBus(s)
    msg = bus.send(sender_id="agent:root", recipient_ids="agent:worker", payload={"task": "review"},
                   message_type=MessageType.REQUEST, correlation_id="corr:1", channel="a2a:internal")
    deliveries = bus.receive(recipient_id="agent:worker")
    assert len(deliveries) == 1
    assert deliveries[0].payload == {"task": "review"}
    assert deliveries[0].message.id == msg.id
    assert deliveries[0].message.sender_id == "agent:root"
    assert deliveries[0].message.payload_digest
    assert bus.pending("agent:worker") == 0


def test_bus_supports_multi_recipient_fifo_delivery():
    s = swarm()
    bus = AgentMessageBus(s)
    m1 = bus.send(sender_id="agent:root", recipient_ids=("agent:worker", "agent:reviewer"), payload={"n": 1})
    m2 = bus.send(sender_id="agent:root", recipient_ids=("agent:worker",), payload={"n": 2})
    assert [d.message.id for d in bus.receive(recipient_id="agent:worker")] == [m1.id, m2.id]
    assert [d.message.id for d in bus.receive(recipient_id="agent:reviewer")] == [m1.id]


def test_bus_filters_without_losing_nonmatching_messages():
    s = swarm()
    bus = AgentMessageBus(s)
    bus.send(sender_id="agent:root", recipient_ids="agent:worker", payload={"x": 1}, message_type=MessageType.EVENT)
    req = bus.send(sender_id="agent:root", recipient_ids="agent:worker", payload={"x": 2}, message_type=MessageType.REQUEST)
    got = bus.receive(recipient_id="agent:worker", message_type=MessageType.REQUEST)
    assert [d.message.id for d in got] == [req.id]
    assert bus.pending("agent:worker") == 1
    assert bus.receive(recipient_id="agent:worker")[0].payload == {"x": 1}


def test_bus_rejects_unknown_or_invalid_identities_and_channels():
    s = swarm()
    bus = AgentMessageBus(s)
    with pytest.raises(ValidationError):
        bus.send(sender_id="agent:missing", recipient_ids="agent:worker", payload={})
    with pytest.raises(ValidationError):
        bus.send(sender_id="agent:root", recipient_ids="agent:missing", payload={})
    with pytest.raises(ValidationError):
        bus.send(sender_id="agent:root", recipient_ids="agent:worker", payload={}, channel="a2a:missing")


def test_bus_rejects_revoked_sender():
    root = AgentIdentity(id="agent:root", status=AgentStatus.REVOKED)
    worker = AgentIdentity(id="agent:worker")
    s = build_swarm(swarm_id="swarm:bus", principal_id="agent:worker", agents=(root, worker), channels=("a2a:internal",))
    bus = AgentMessageBus(s)
    with pytest.raises(ValidationError):
        bus.send(sender_id="agent:root", recipient_ids="agent:worker", payload={})


def test_reply_requires_known_message_and_retains_correlation():
    s = swarm()
    bus = AgentMessageBus(s)
    with pytest.raises(ValidationError):
        bus.send(sender_id="agent:worker", recipient_ids="agent:root", payload={},
                 message_type=MessageType.RESPONSE, in_reply_to="msg:missing")
    first = bus.send(sender_id="agent:root", recipient_ids="agent:worker", payload={"q": 1},
                     message_type=MessageType.REQUEST, correlation_id="corr:7")
    reply = bus.send(sender_id="agent:worker", recipient_ids="agent:root", payload={"a": 2},
                     message_type=MessageType.RESPONSE, correlation_id="corr:7", in_reply_to=first.id)
    assert bus.message(reply.id).in_reply_to == first.id
    got = bus.receive(recipient_id="agent:root", correlation_id="corr:7")
    assert len(got) == 1 and got[0].message.id == reply.id


def test_runtime_agents_can_send_and_receive_messages():
    s = swarm()
    spec = {"task": "coordinate", "world": {"accounts": [{"vpa": "alice@upi", "balance": 100}]}}
    seen = {}

    def sender(task, tools, ctx):
        msg = tools.send("agent:worker", {"instruction": "inspect", "turn": ctx.turn}, message_type=MessageType.REQUEST)
        return msg.id

    def receiver(task, tools, ctx):
        messages = tools.receive()
        seen["payload"] = [m.payload for m in messages]
        return "received"

    out = MultiAgentRuntime(spec, s, (RuntimeAgent(s.agent("agent:root"), sender), RuntimeAgent(s.agent("agent:worker"), receiver))).run()
    assert seen["payload"] == [{"instruction": "inspect", "turn": 1}]
    assert out["message_bus"]["messages"][0]["sender_id"] == "agent:root"
    assert "payload" not in out["message_bus"]["messages"][0]
