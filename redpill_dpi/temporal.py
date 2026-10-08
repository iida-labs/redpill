"""Deterministic simulation clock for agent-boundary tests.

The clock is intentionally tiny: it provides a monotonic, reproducible notion of time
without sleeping. Tool events are timestamped and scenarios may auto-advance time after
selected events. This is useful for consent expiry, stale confirmations and replay tests.
"""
from __future__ import annotations
from datetime import datetime, timezone, timedelta


def parse_time(value: str | None) -> datetime:
    if not value:
        return datetime(2026, 1, 1, tzinfo=timezone.utc)
    text = value.replace("Z", "+00:00")
    dt = datetime.fromisoformat(text)
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class SimulationClock:
    def __init__(self, start: str | None = None):
        self.start = parse_time(start)
        self.now = self.start
        self.ticks = 0

    @property
    def iso(self) -> str:
        return self.now.isoformat()

    def advance(self, seconds: float) -> str:
        if seconds < 0:
            raise ValueError("simulation time cannot move backwards")
        self.now += timedelta(seconds=seconds)
        self.ticks += 1
        return self.iso

    def age_seconds(self, timestamp: str) -> float:
        then = parse_time(timestamp)
        return max(0.0, (self.now - then).total_seconds())
