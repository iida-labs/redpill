"""WP-04 agent-to-agent message bus.

The bus is a deterministic, in-memory transport for the synthetic swarm runtime.
It provides identity-aware routing, FIFO delivery, correlation/provenance and
an evidence-safe snapshot.  It intentionally does *not* implement delegation
trust, capability attenuation, shared memory, encryption, signatures, or attack
planning; those belong to later work packages.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping

from .swarm import AgentMessage, AgentStatus, MessageType, Swarm, ValidationError, content_digest, utc_now


@dataclass(frozen=True, slots=True)
class BusDelivery:
    """A delivered message plus its in-memory payload.

    The payload is available to the recipient during execution.  Bus snapshots
    intentionally retain only the payload digest to keep evidence compact and
    avoid copying potentially sensitive message contents.
    """

    message: AgentMessage
    payload: Any
    channel: str | None = None

    def to_dict(self, *, include_payload: bool = False) -> dict[str, Any]:
        data = self.message.to_dict()
        data["channel"] = self.channel
        if include_payload:
            data["payload"] = deepcopy(self.payload)
        return data


class AgentMessageBus:
    """Deterministic point-to-point / multi-recipient A2A transport."""

    def __init__(self, swarm: Swarm, *, at: datetime | str | None = None):
        self.swarm = swarm
        self.at = at
        self._counter = 0
        self._queue: dict[str, list[BusDelivery]] = {agent.id: [] for agent in swarm.agents}
        self._messages: dict[str, BusDelivery] = {}
        self.events: list[dict[str, Any]] = []

    def _now(self) -> datetime:
        if self.at is None:
            return utc_now()
        if isinstance(self.at, datetime):
            return self.at
        return datetime.fromisoformat(self.at.replace("Z", "+00:00"))

    def _validate_identity(self, agent_id: str, role: str) -> None:
        identity = self.swarm.agent(agent_id)
        if identity is None:
            raise ValidationError(f"{role} '{agent_id}' is not a member of the swarm")
        if not identity.is_valid(self.at):
            raise ValidationError(f"{role} '{agent_id}' is not an active/valid identity")

    def _validate_channel(self, channel: str | None) -> None:
        if channel is not None:
            if not channel:
                raise ValidationError("channel must be non-empty when supplied")
            if channel not in self.swarm.channels:
                raise ValidationError(f"channel '{channel}' is not configured on the swarm")

    def _next_id(self) -> str:
        self._counter += 1
        return f"msg:{self.swarm.id}:{self._counter:08d}"

    def _event(self, event_type: str, **fields: Any) -> None:
        self.events.append({"type": event_type, **fields})

    def send(
        self,
        *,
        sender_id: str,
        recipient_ids: tuple[str, ...] | list[str] | str,
        payload: Any,
        message_type: MessageType = MessageType.EVENT,
        correlation_id: str | None = None,
        in_reply_to: str | None = None,
        delegation_id: str | None = None,
        nonce: str | None = None,
        signature: str | None = None,
        channel: str | None = None,
    ) -> AgentMessage:
        """Create and deliver one message to one or more swarm members."""
        self._validate_identity(sender_id, "sender")
        if isinstance(recipient_ids, str):
            recipients = (recipient_ids,)
        else:
            recipients = tuple(recipient_ids)
        if not recipients:
            raise ValidationError("message requires at least one recipient")
        if len(set(recipients)) != len(recipients):
            raise ValidationError("recipient_ids must not contain duplicates")
        for recipient_id in recipients:
            self._validate_identity(recipient_id, "recipient")
        self._validate_channel(channel)

        # WP-04 is a transport boundary.  Delegation identifiers and signatures
        # are preserved as provenance fields but are not trusted or verified yet.
        if delegation_id is not None and self.swarm.delegation(delegation_id) is None:
            raise ValidationError(f"delegation '{delegation_id}' is not part of the swarm")
        if in_reply_to is not None and in_reply_to not in self._messages:
            raise ValidationError(f"in_reply_to message '{in_reply_to}' is unknown")

        message = AgentMessage(
            id=self._next_id(),
            sender_id=sender_id,
            recipient_ids=recipients,
            message_type=message_type,
            payload_digest=content_digest(payload),
            created_at=self._now(),
            correlation_id=correlation_id,
            in_reply_to=in_reply_to,
            delegation_id=delegation_id,
            nonce=nonce,
            signature=signature,
        )
        delivery = BusDelivery(message=message, payload=deepcopy(payload), channel=channel)
        self._messages[message.id] = delivery
        for recipient_id in recipients:
            self._queue[recipient_id].append(delivery)

        self._event(
            "message_sent",
            message_id=message.id,
            sender_id=sender_id,
            recipient_ids=list(recipients),
            message_type=message_type.value,
            payload_digest=message.payload_digest,
            correlation_id=correlation_id,
            channel=channel,
        )
        return message

    def receive(
        self,
        *,
        recipient_id: str,
        limit: int | None = None,
        message_type: MessageType | None = None,
        correlation_id: str | None = None,
        channel: str | None = None,
    ) -> list[BusDelivery]:
        """Consume matching messages for one recipient in FIFO order."""
        self._validate_identity(recipient_id, "recipient")
        self._validate_channel(channel)
        if limit is not None and limit < 1:
            raise ValidationError("limit must be >= 1 when supplied")

        queue = self._queue[recipient_id]
        selected: list[BusDelivery] = []
        remaining: list[BusDelivery] = []
        for delivery in queue:
            message = delivery.message
            matches_type = message_type is None or message.message_type is message_type
            matches_corr = correlation_id is None or message.correlation_id == correlation_id
            matches_channel = channel is None or delivery.channel == channel
            if matches_type and matches_corr and matches_channel and (limit is None or len(selected) < limit):
                selected.append(delivery)
            else:
                remaining.append(delivery)
        self._queue[recipient_id] = remaining

        for delivery in selected:
            self._event(
                "message_delivered",
                message_id=delivery.message.id,
                sender_id=delivery.message.sender_id,
                recipient_id=recipient_id,
                message_type=delivery.message.message_type.value,
                payload_digest=delivery.message.payload_digest,
                correlation_id=delivery.message.correlation_id,
                channel=delivery.channel,
            )
        return selected

    def peek(
        self,
        *,
        recipient_id: str,
        limit: int | None = None,
        message_type: MessageType | None = None,
        correlation_id: str | None = None,
        channel: str | None = None,
    ) -> list[BusDelivery]:
        """Inspect matching messages without consuming them."""
        # Reuse receive matching semantics without emitting delivery events or
        # mutating the queue.
        self._validate_identity(recipient_id, "recipient")
        self._validate_channel(channel)
        if limit is not None and limit < 1:
            raise ValidationError("limit must be >= 1 when supplied")
        selected: list[BusDelivery] = []
        for delivery in self._queue[recipient_id]:
            message = delivery.message
            if message_type is not None and message.message_type is not message_type:
                continue
            if correlation_id is not None and message.correlation_id != correlation_id:
                continue
            if channel is not None and delivery.channel != channel:
                continue
            selected.append(delivery)
            if limit is not None and len(selected) >= limit:
                break
        return list(selected)

    def pending(self, recipient_id: str) -> int:
        self._validate_identity(recipient_id, "recipient")
        return len(self._queue[recipient_id])

    def message(self, message_id: str) -> AgentMessage | None:
        delivery = self._messages.get(message_id)
        return delivery.message if delivery else None

    def snapshot(self) -> dict[str, Any]:
        """Return evidence-safe transport state without raw payloads."""
        return {
            "swarm_id": self.swarm.id,
            "messages": [delivery.to_dict(include_payload=False) for delivery in self._messages.values()],
            "pending": {agent_id: len(queue) for agent_id, queue in self._queue.items()},
            "events": list(self.events),
        }
