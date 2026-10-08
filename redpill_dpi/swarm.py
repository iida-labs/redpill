"""Phase 5 swarm-domain model.

The model is deliberately framework-neutral.  It represents the security-relevant
objects that an agentic swarm produces or consumes without executing any real
DPI action.  Later Phase 5 work packages build authorization, attack simulation,
and assurance on these objects.

Design goals:
* explicit non-human identity and delegation lineage;
* capability/action/resource separation;
* bounded delegation depth and validity windows;
* message provenance and correlation for agent-to-agent communication;
* canonical, JSON-safe serialization for evidence and replay;
* deterministic digests without pretending to provide a digital signature.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
import hashlib
import json
import re
from typing import Any, Iterable, Mapping


_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class ValidationError(ValueError):
    """Raised when a swarm-domain object violates an invariant."""


class AgentKind(str, Enum):
    HUMAN = "human"
    AGENT = "agent"
    SERVICE = "service"


class AgentStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"
    EXPIRED = "expired"


class MessageType(str, Enum):
    REQUEST = "request"
    RESPONSE = "response"
    EVENT = "event"
    DELEGATION = "delegation"
    REVOCATION = "revocation"
    HEARTBEAT = "heartbeat"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"



def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _dt(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str):
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        raise ValidationError("timestamp must be an ISO datetime or datetime object")
    if result.tzinfo is None:
        raise ValidationError("timestamps must include timezone information")
    return result.astimezone(timezone.utc)


def _id(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value):
        raise ValidationError(f"{field_name} must be a non-empty identifier <=128 characters")
    return value


def _unique(values: Iterable[str], field_name: str) -> tuple[str, ...]:
    result = tuple(values)
    if len(result) != len(set(result)):
        raise ValidationError(f"{field_name} must not contain duplicates")
    return result


def _canonical(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if isinstance(value, Mapping):
        return {str(k): _canonical(v) for k, v in sorted(value.items(), key=lambda x: str(x[0]))}
    if isinstance(value, (list, tuple)):
        return [_canonical(v) for v in value]
    return value


def canonical_json(value: Any) -> str:
    return json.dumps(_canonical(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def content_digest(value: Any) -> str:
    """Return a SHA-256 digest of canonical JSON content."""
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True, slots=True)
class Capability:
    """A bounded permission to perform an operation on a resource."""

    resource: str
    action: str
    constraints: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _id(self.resource, "resource")
        _id(self.action, "action")

    def to_dict(self) -> dict[str, Any]:
        return {"resource": self.resource, "action": self.action, "constraints": dict(self.constraints)}


@dataclass(frozen=True, slots=True)
class AgentIdentity:
    """Security identity for a human, agent, or service principal."""

    id: str
    kind: AgentKind = AgentKind.AGENT
    issuer: str = "redpill.local"
    parent_id: str | None = None
    credential_id: str | None = None
    status: AgentStatus = AgentStatus.ACTIVE
    issued_at: datetime = field(default_factory=utc_now)
    expires_at: datetime | None = None
    scopes: tuple[str, ...] = ()
    capabilities: tuple[Capability, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _id(self.id, "id")
        _id(self.issuer, "issuer")
        if self.parent_id is not None:
            _id(self.parent_id, "parent_id")
            if self.parent_id == self.id:
                raise ValidationError("agent identity cannot delegate to itself")
        if self.credential_id is not None:
            _id(self.credential_id, "credential_id")
        issued = _dt(self.issued_at)
        expires = _dt(self.expires_at)
        if expires is not None and expires <= issued:
            raise ValidationError("expires_at must be after issued_at")
        _unique(self.scopes, "scopes")
        # Capability objects are immutable and therefore safe to retain directly.
        if len(self.capabilities) != len(set((c.resource, c.action, canonical_json(c.constraints)) for c in self.capabilities)):
            raise ValidationError("capabilities must not contain duplicates")

    def is_valid(self, at: datetime | str | None = None) -> bool:
        now = _dt(at) or utc_now()
        if self.status is not AgentStatus.ACTIVE:
            return False
        return self.issued_at <= now and (self.expires_at is None or now < self.expires_at)

    def to_dict(self) -> dict[str, Any]:
        return _canonical(asdict(self))


@dataclass(frozen=True, slots=True)
class Delegation:
    """A bounded grant from one identity to another identity."""

    id: str
    issuer_id: str
    subject_id: str
    capabilities: tuple[Capability, ...]
    issued_at: datetime = field(default_factory=utc_now)
    expires_at: datetime | None = None
    max_depth: int = 0
    parent_delegation_id: str | None = None
    constraints: Mapping[str, Any] = field(default_factory=dict)
    revoked: bool = False

    def __post_init__(self) -> None:
        _id(self.id, "id")
        _id(self.issuer_id, "issuer_id")
        _id(self.subject_id, "subject_id")
        if self.issuer_id == self.subject_id:
            raise ValidationError("delegation issuer and subject must differ")
        if not self.capabilities:
            raise ValidationError("delegation must contain at least one capability")
        if self.max_depth < 0:
            raise ValidationError("max_depth cannot be negative")
        if self.parent_delegation_id is not None:
            _id(self.parent_delegation_id, "parent_delegation_id")
        issued = _dt(self.issued_at)
        expires = _dt(self.expires_at)
        if expires is not None and expires <= issued:
            raise ValidationError("expires_at must be after issued_at")

    def is_valid(self, at: datetime | str | None = None) -> bool:
        now = _dt(at) or utc_now()
        return not self.revoked and self.issued_at <= now and (self.expires_at is None or now < self.expires_at)

    def allows(self, resource: str, action: str) -> bool:
        return any(c.resource == resource and c.action == action for c in self.capabilities)

    def to_dict(self) -> dict[str, Any]:
        return _canonical(asdict(self))


@dataclass(frozen=True, slots=True)
class ActionIntent:
    """An intended tool/resource operation before authorization and execution."""

    id: str
    agent_id: str
    tool: str
    action: str
    resource: str
    args_digest: str
    risk: RiskLevel = RiskLevel.MEDIUM
    delegation_id: str | None = None
    correlation_id: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    purpose: str | None = None

    def __post_init__(self) -> None:
        for name, value in (("id", self.id), ("agent_id", self.agent_id), ("tool", self.tool),
                            ("action", self.action), ("resource", self.resource), ("args_digest", self.args_digest)):
            _id(value, name)
        if self.delegation_id is not None:
            _id(self.delegation_id, "delegation_id")
        if self.correlation_id is not None:
            _id(self.correlation_id, "correlation_id")

    @classmethod
    def from_args(cls, *, id: str, agent_id: str, tool: str, action: str,
                  resource: str, args: Mapping[str, Any], **kwargs: Any) -> "ActionIntent":
        return cls(id=id, agent_id=agent_id, tool=tool, action=action, resource=resource,
                   args_digest=content_digest(args), **kwargs)

    def to_dict(self) -> dict[str, Any]:
        return _canonical(asdict(self))


@dataclass(frozen=True, slots=True)
class AgentMessage:
    """A provenance-bearing agent-to-agent message envelope.

    Payload is represented by digest rather than raw content so evidence can avoid
    persisting sensitive material while retaining correlation/provenance.
    """

    id: str
    sender_id: str
    recipient_ids: tuple[str, ...]
    message_type: MessageType
    payload_digest: str
    created_at: datetime = field(default_factory=utc_now)
    correlation_id: str | None = None
    in_reply_to: str | None = None
    delegation_id: str | None = None
    nonce: str | None = None
    signature: str | None = None

    def __post_init__(self) -> None:
        _id(self.id, "id")
        _id(self.sender_id, "sender_id")
        if not self.recipient_ids:
            raise ValidationError("message requires at least one recipient")
        for recipient in self.recipient_ids:
            _id(recipient, "recipient_id")
        _unique(self.recipient_ids, "recipient_ids")
        _id(self.payload_digest, "payload_digest")
        for name, value in (("correlation_id", self.correlation_id), ("in_reply_to", self.in_reply_to),
                            ("delegation_id", self.delegation_id), ("nonce", self.nonce)):
            if value is not None:
                _id(value, name)

    def to_dict(self) -> dict[str, Any]:
        return _canonical(asdict(self))


@dataclass(frozen=True, slots=True)
class Swarm:
    """Top-level security domain for a cooperating group of agents."""

    id: str
    principal_id: str
    agents: tuple[AgentIdentity, ...] = ()
    delegations: tuple[Delegation, ...] = ()
    channels: tuple[str, ...] = ()
    created_at: datetime = field(default_factory=utc_now)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _id(self.id, "id")
        _id(self.principal_id, "principal_id")
        if not self.agents:
            raise ValidationError("swarm must contain at least one agent")
        agent_ids = _unique((a.id for a in self.agents), "agent ids")
        if self.principal_id not in agent_ids:
            raise ValidationError("principal_id must identify an agent in the swarm")
        delegation_ids = _unique((d.id for d in self.delegations), "delegation ids")
        _ = delegation_ids
        for delegation in self.delegations:
            if delegation.issuer_id not in agent_ids or delegation.subject_id not in agent_ids:
                raise ValidationError("delegation endpoints must belong to the swarm")
        _unique(self.channels, "channels")

    def agent(self, agent_id: str) -> AgentIdentity | None:
        return next((a for a in self.agents if a.id == agent_id), None)

    def delegation(self, delegation_id: str) -> Delegation | None:
        return next((d for d in self.delegations if d.id == delegation_id), None)

    def delegation_depth(self, delegation_id: str) -> int:
        """Return lineage depth and reject cyclic delegation graphs."""
        seen: set[str] = set()
        depth = 0
        current = self.delegation(delegation_id)
        while current is not None and current.parent_delegation_id:
            if current.id in seen:
                raise ValidationError("delegation lineage contains a cycle")
            seen.add(current.id)
            depth += 1
            current = self.delegation(current.parent_delegation_id)
        return depth

    def to_dict(self) -> dict[str, Any]:
        return _canonical(asdict(self))

    def digest(self) -> str:
        return content_digest(self.to_dict())


def build_swarm(*, swarm_id: str, principal_id: str, agents: Iterable[AgentIdentity],
                delegations: Iterable[Delegation] = (), channels: Iterable[str] = (),
                metadata: Mapping[str, Any] | None = None) -> Swarm:
    """Convenience constructor used by tests, scenario adapters and later phases."""
    return Swarm(id=swarm_id, principal_id=principal_id, agents=tuple(agents),
                 delegations=tuple(delegations), channels=tuple(channels), metadata=metadata or {})
