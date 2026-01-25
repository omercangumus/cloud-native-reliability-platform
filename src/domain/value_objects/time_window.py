"""
Time Window value object.

Represents a bounded time period used for SLO calculations,
anomaly detection windows, and metric aggregation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True, slots=True)
class TimeWindow:
    """Immutable time window with start, end, and computed duration."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        if self.end < self.start:
            raise ValueError(
                f"TimeWindow end ({self.end}) cannot precede start ({self.start})"
            )

    @property
    def duration(self) -> timedelta:
        return self.end - self.start

    @property
    def duration_seconds(self) -> float:
        return self.duration.total_seconds()

    def contains(self, timestamp: datetime) -> bool:
        """Check whether a timestamp falls within this window."""
        return self.start <= timestamp <= self.end

    @classmethod
    def last_n_hours(cls, hours: int) -> TimeWindow:
        """Create a window from N hours ago until now."""
        now = datetime.now(timezone.utc)
        return cls(start=now - timedelta(hours=hours), end=now)

    @classmethod
    def last_n_minutes(cls, minutes: int) -> TimeWindow:
        """Create a window from N minutes ago until now."""
        now = datetime.now(timezone.utc)
        return cls(start=now - timedelta(minutes=minutes), end=now)
