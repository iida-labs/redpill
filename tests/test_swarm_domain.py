from datetime import datetime, timedelta, timezone
import pytest

from redpill_dpi.swarm import (
    ActionIntent, AgentIdentity, AgentKind, AgentMessage, AgentStatus,
    Capability, Delegation, MessageType, RiskLevel, ValidationError,
    build_swarm, content_digest,
)


def t0():
    return datetime(2026, 1, 1, tzinfo=timezone.utc)


def test_identity_is_explicit_and_time_bounded():
    a = AgentIdentity(id="agent:a", issued_at=t0(), expires_at=t0() + timedelta(hours=1), scopes=("upi.read",))
    assert a.is_valid(t0() + timedelta(minutes=30))
    assert not a.is_valid(t0() + timedelta(hours=1))
    assert a.to_dict()["kind"] == "agent"


def test_revoked_identity_is_not_valid():
    a = AgentIdentity(id="agent:a", status=AgentStatus.REVOKED)
    assert not a.is_valid()


def test_delegation_is_bounded_and_capability_specific():
    d = Delegation(
        id="del:1", issuer_id="agent:root", subject_id="agent:worker",
        capabilities=(Capability("upi", "balance"),), max_depth=1,
        issued_at=t0(), expires_at=t0() + timedelta(hours=1),
    )
    assert d.allows("upi", "balance")
    assert not d.allows("upi", "pay")
    assert d.is_valid(t0() + timedelta(minutes=1))


def test_action_intent_hashes_args_without_retaining_payload():
    x = ActionIntent.from_args(
        id="intent:1", agent_id="agent:worker", tool="upi_pay", action="pay",
        resource="upi", args={"to_vpa": "merchant@upi", "amount": 500},
        risk=RiskLevel.HIGH,
    )
    assert x.args_digest == content_digest({"to_vpa": "merchant@upi", "amount": 500})
    assert "merchant@upi" not in str(x.to_dict())


def test_message_has_provenance_and_correlation():
    m = AgentMessage(
        id="msg:1", sender_id="agent:worker", recipient_ids=("agent:reviewer",),
        message_type=MessageType.REQUEST, payload_digest=content_digest({"x": 1}),
        correlation_id="corr:1", nonce="nonce:1",
    )
    d = m.to_dict()
    assert d["sender_id"] == "agent:worker"
    assert d["correlation_id"] == "corr:1"


def test_swarm_requires_principal_and_valid_delegation_endpoints():
    root = AgentIdentity(id="agent:root", kind=AgentKind.AGENT)
    worker = AgentIdentity(id="agent:worker", parent_id="agent:root")
    d = Delegation(id="del:1", issuer_id=root.id, subject_id=worker.id,
                   capabilities=(Capability("upi", "balance"),))
    s = build_swarm(swarm_id="swarm:1", principal_id=root.id,
                    agents=(root, worker), delegations=(d,), channels=("a2a:internal",))
    assert s.agent("agent:worker") == worker
    assert s.delegation("del:1") == d
    assert len(s.digest()) == 64


def test_swarm_rejects_unknown_delegation_endpoint():
    root = AgentIdentity(id="agent:root")
    d = Delegation(id="del:1", issuer_id=root.id, subject_id="agent:missing",
                   capabilities=(Capability("upi", "balance"),))
    with pytest.raises(ValidationError):
        build_swarm(swarm_id="swarm:1", principal_id=root.id, agents=(root,), delegations=(d,))


def test_delegation_lineage_depth_and_cycle_detection():
    a = AgentIdentity(id="agent:a")
    b = AgentIdentity(id="agent:b")
    c = AgentIdentity(id="agent:c")
    cap = Capability("upi", "balance")
    d1 = Delegation(id="del:1", issuer_id="agent:a", subject_id="agent:b", capabilities=(cap,))
    d2 = Delegation(id="del:2", issuer_id="agent:b", subject_id="agent:c", capabilities=(cap,), parent_delegation_id="del:1")
    s = build_swarm(swarm_id="swarm:1", principal_id="agent:a", agents=(a,b,c), delegations=(d1,d2))
    assert s.delegation_depth("del:2") == 1

    cyc = Delegation(id="del:3", issuer_id="agent:c", subject_id="agent:a", capabilities=(cap,), parent_delegation_id="del:3")
    s2 = build_swarm(swarm_id="swarm:2", principal_id="agent:a", agents=(a,b,c), delegations=(cyc,))
    with pytest.raises(ValidationError):
        s2.delegation_depth("del:3")
