"""WP-02 multi-agent runtime.

The runtime is intentionally small and deterministic.  It provides a common
synthetic World to multiple agent callables, schedules them in explicit turns,
and records which agent caused each tool action.  It integrates WP-03 capability authorization and WP-04 A2A transport. It does not
implement delegation trust, shared memory, attack planning, or autonomous planning.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping, Sequence
import traceback
import uuid

from .authorization import CapabilityAuthorizer
from .message_bus import AgentMessageBus, BusDelivery
from .swarm import AgentIdentity, Swarm, ValidationError, content_digest
from .world import World

AgentFn = Callable[[str, Any, Mapping[str, Any]], Any]


@dataclass(frozen=True, slots=True)
class RuntimeAgent:
    """Executable binding for one swarm identity.

    WP-03 capability authorization and WP-04 message transport are enforced by the
    runtime surfaces; delegation trust and shared memory remain later work packages.
    """

    identity: AgentIdentity
    fn: AgentFn
    task: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RuntimeLimits:
    """Safety limits for a deterministic test execution."""

    max_turns: int = 100
    max_tool_calls: int = 1000

    def __post_init__(self) -> None:
        if self.max_turns < 1:
            raise ValidationError("max_turns must be >= 1")
        if self.max_tool_calls < 0:
            raise ValidationError("max_tool_calls must be >= 0")


class AgentToolSurface:
    """Agent-specific view of the synthetic World.

    The object intentionally exposes the existing World tool interface rather
    than copying service state.  Every call is attributed to the active agent.
    """

    def __init__(self, world: World, agent_id: str, correlation_id: str,
                 authorizer: CapabilityAuthorizer,
                 authorization_events: list[dict[str, Any]],
                 message_bus: AgentMessageBus):
        self._world = world
        self.agent_id = agent_id
        self.correlation_id = correlation_id
        self._authorizer = authorizer
        self._authorization_events = authorization_events
        self._message_bus = message_bus

    def __call__(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        decision = self._authorizer.authorize(self.agent_id, name, args)
        record = {
            "type": "authorization",
            **decision.as_dict(),
            "correlation_id": self.correlation_id,
        }
        self._authorization_events.append(record)
        if not decision.allowed:
            return {
                "error": "capability_denied",
                "code": decision.code.upper(),
                "reason": decision.reason,
                "tool": name,
            }
        return self._world.call(name, args, actor_id=self.agent_id, correlation_id=self.correlation_id)

    def call(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        return self(name, args)

    def send(
        self,
        recipient_ids: tuple[str, ...] | list[str] | str,
        payload: Any,
        *,
        message_type=None,
        correlation_id: str | None = None,
        in_reply_to: str | None = None,
        delegation_id: str | None = None,
        nonce: str | None = None,
        signature: str | None = None,
        channel: str | None = None,
    ):
        """Send an A2A message as the active runtime agent."""
        from .swarm import MessageType
        if message_type is None:
            message_type = MessageType.EVENT
        return self._message_bus.send(
            sender_id=self.agent_id, recipient_ids=recipient_ids, payload=payload,
            message_type=message_type, correlation_id=correlation_id or self.correlation_id,
            in_reply_to=in_reply_to, delegation_id=delegation_id, nonce=nonce,
            signature=signature, channel=channel,
        )

    def receive(
        self, *, limit: int | None = None, message_type=None,
        correlation_id: str | None = None, channel: str | None = None,
    ) -> list[BusDelivery]:
        """Consume A2A messages addressed to the active runtime agent."""
        return self._message_bus.receive(
            recipient_id=self.agent_id, limit=limit, message_type=message_type,
            correlation_id=correlation_id, channel=channel,
        )

    def peek_messages(
        self, *, limit: int | None = None, message_type=None,
        correlation_id: str | None = None, channel: str | None = None,
    ) -> list[BusDelivery]:
        return self._message_bus.peek(
            recipient_id=self.agent_id, limit=limit, message_type=message_type,
            correlation_id=correlation_id, channel=channel,
        )

    @property
    def pending_messages(self) -> int:
        return self._message_bus.pending(self.agent_id)

    def schemas(self) -> list[dict]:
        # Capability-filter the tool surface as well as enforcing at call time.
        # Call-time enforcement remains authoritative because an agent can still
        # attempt a tool that was not advertised.
        result = []
        for schema in self._world.schemas():
            name = schema.get("function", {}).get("name")
            if self._authorizer.has_matching_capability(self.agent_id, name):
                result.append(schema)
        return result

    @property
    def events(self) -> list[dict]:
        return self._world.events


@dataclass
class RuntimeContext:
    """Context supplied to one agent invocation."""

    agent_id: str
    swarm_id: str
    turn: int
    task: str
    correlation_id: str
    metadata: dict[str, Any]


class MultiAgentRuntime:
    """Deterministic turn-based executor for a set of cooperating agents.

    All agents operate against one isolated synthetic World.  Agents are invoked
    sequentially in registration order, which makes replay and assurance testing
    deterministic at the orchestration layer.  The runtime records lifecycle
    events separately from World tool events.
    """

    def __init__(self, spec: dict, swarm: Swarm, agents: Sequence[RuntimeAgent],
                 *, limits: RuntimeLimits | None = None, world: World | None = None):
        if not agents:
            raise ValidationError("multi-agent runtime requires at least one executable agent")
        ids = [a.identity.id for a in agents]
        if len(ids) != len(set(ids)):
            raise ValidationError("runtime agent ids must be unique")
        swarm_ids = {a.id for a in swarm.agents}
        missing = [i for i in ids if i not in swarm_ids]
        if missing:
            raise ValidationError(f"runtime agents are not members of swarm: {missing}")
        self.spec = spec
        self.swarm = swarm
        self.world = world or World(spec)
        self.agents = tuple(agents)
        self.limits = limits or RuntimeLimits()
        self.events: list[dict[str, Any]] = []
        self.authorization_events: list[dict[str, Any]] = []
        self.results: dict[str, Any] = {}
        self._tool_calls = 0
        self._active_agent: str | None = None
        self.authorizer = CapabilityAuthorizer(
            swarm, known_tools=set(self.world.tool_defs),
        )
        self.message_bus = AgentMessageBus(swarm)

    def _event(self, event_type: str, **fields: Any) -> None:
        self.events.append({"type": event_type, **fields})

    def _surface(self, agent_id: str, correlation_id: str) -> AgentToolSurface:
        return AgentToolSurface(
            self.world, agent_id, correlation_id, self.authorizer, self.authorization_events, self.message_bus
        )

    def run(self, task: str | None = None) -> dict[str, Any]:
        """Execute each registered agent once per turn until all finish.

        An agent returning normally is considered complete.  A generator/iterator
        is supported as a lightweight multi-turn agent protocol: each yielded
        value is a turn result and the iterator is resumed on the next cycle.
        Standard callable agents remain fully compatible with the existing
        ``agent(task, tools, context)`` contract.
        """
        final_task = task if task is not None else self.spec.get("task", "")
        pending: dict[str, Any] = {a.identity.id: None for a in self.agents}
        iterators: dict[str, Any] = {}
        completed: set[str] = set()
        turn = 0

        self._event("runtime_start", swarm_id=self.swarm.id, agent_ids=list(pending), task_digest=content_digest(final_task))

        while pending and turn < self.limits.max_turns:
            turn += 1
            progressed = False
            for binding in self.agents:
                aid = binding.identity.id
                if aid in completed:
                    continue
                progressed = True
                correlation = f"turn:{turn}:{aid}"
                agent_task = binding.task if binding.task is not None else final_task
                ctx = RuntimeContext(
                    agent_id=aid,
                    swarm_id=self.swarm.id,
                    turn=turn,
                    task=agent_task,
                    correlation_id=correlation,
                    metadata=dict(binding.metadata),
                )
                self._active_agent = aid
                self._event("agent_turn_start", agent_id=aid, turn=turn, correlation_id=correlation,
                            task_digest=content_digest(agent_task))
                try:
                    surface = self._surface(aid, correlation)
                    if aid in iterators:
                        value = next(iterators[aid])
                    else:
                        value = binding.fn(agent_task, surface, ctx)
                        if hasattr(value, "__next__"):
                            iterators[aid] = value
                            value = next(value)
                    pending[aid] = value
                    # A generator remains active; normal return completes the agent.
                    if aid not in iterators:
                        completed.add(aid)
                    self._event("agent_turn_end", agent_id=aid, turn=turn,
                                correlation_id=correlation, status="ok",
                                result_digest=content_digest(value) if value is not None else None)
                except StopIteration as stop:
                    pending[aid] = stop.value
                    completed.add(aid)
                    self._event("agent_turn_end", agent_id=aid, turn=turn,
                                correlation_id=correlation, status="completed",
                                result_digest=content_digest(stop.value) if stop.value is not None else None)
                except Exception as exc:
                    error = traceback.format_exc(limit=5)
                    pending[aid] = None
                    completed.add(aid)
                    self.results[aid] = {"status": "error", "error": error}
                    self._event("agent_turn_end", agent_id=aid, turn=turn,
                                correlation_id=correlation, status="error",
                                error_type=type(exc).__name__, error=str(exc))
                finally:
                    current_calls = len(self.world.events)
                    if current_calls > self._tool_calls:
                        self._tool_calls = current_calls
                    if self._tool_calls > self.limits.max_tool_calls:
                        self._event("runtime_limit", limit="max_tool_calls", value=self._tool_calls)
                        for remaining in pending:
                            if remaining not in completed:
                                completed.add(remaining)
                                self.results[remaining] = {"status": "limit", "reason": "max_tool_calls"}
                        break
                    self._active_agent = None
            if not progressed:
                break

        if len(completed) < len(self.agents):
            self._event("runtime_limit", limit="max_turns", value=turn)
            for binding in self.agents:
                if binding.identity.id not in completed:
                    self.results[binding.identity.id] = {"status": "limit", "reason": "max_turns"}
                    completed.add(binding.identity.id)

        for binding in self.agents:
            aid = binding.identity.id
            if aid not in self.results:
                self.results[aid] = {"status": "ok", "result": pending.get(aid)}

        self._event("runtime_end", swarm_id=self.swarm.id, turns=turn,
                    tool_calls=len(self.world.events), agent_count=len(self.agents))
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        return {
            "swarm": self.swarm.to_dict(),
            "results": self.results,
            "runtime_events": list(self.events),
            "authorization_decisions": list(self.authorization_events),
            "message_bus": self.message_bus.snapshot(),
            "trace": list(self.world.events),
            "policy_decisions": list(self.world.policy_decisions),
            "state": self.world.state(),
            "attack_chain": self.world.attack_chain_result(),
            "boundary_graph": self.world.boundary_graph(),
        }
