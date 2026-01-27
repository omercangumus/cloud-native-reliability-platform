"""
Sliding Window — Time-based window with automatic eviction.

Maintains a window of recent observations within a configurable
time span. Items outside the window are automatically evicted.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta, timezone
from typing import NamedTuple


class TimestampedValue(NamedTuple):
    """A value associated with a timestamp."""

    timestamp: datetime
    value: float


class SlidingWindow:
    """
    Time-based sliding window for metric aggregation.

    Automatically evicts entries older than `window_duration`.

    Complexity:
        add     — O(1) amortized (eviction may scan old entries)
        mean    — O(n) over current window
        std_dev — O(n)
    """

    def __init__(self, window_seconds: float = 300.0) -> None:
        self._window = timedelta(seconds=window_seconds)
        self._entries: deque[TimestampedValue] = deque()

    def add(self, value: float, timestamp: datetime | None = None) -> None:
        """Add a value to the window, evicting stale entries."""
        ts = timestamp or datetime.now(timezone.utc)
        self._entries.append(TimestampedValue(ts, value))
        self._evict(ts)

    def _evict(self, now: datetime) -> None:
        cutoff = now - self._window
        while self._entries and self._entries[0].timestamp < cutoff:
            self._entries.popleft()

    @property
    def values(self) -> list[float]:
        """Current values in the window (oldest first)."""
        self._evict(datetime.now(timezone.utc))
        return [e.value for e in self._entries]

    @property
    def count(self) -> int:
        self._evict(datetime.now(timezone.utc))
        return len(self._entries)

    def mean(self) -> float:
        vals = self.values
        return sum(vals) / len(vals) if vals else 0.0

    def variance(self) -> float:
        vals = self.values
        if len(vals) < 2:
            return 0.0
        m = sum(vals) / len(vals)
        return sum((v - m) ** 2 for v in vals) / (len(vals) - 1)

    def std_dev(self) -> float:
        return self.variance() ** 0.5

    def min(self) -> float:
        vals = self.values
        return min(vals) if vals else 0.0

    def max(self) -> float:
        vals = self.values
        return max(vals) if vals else 0.0

    def sum(self) -> float:
        return sum(self.values)

    def clear(self) -> None:
        self._entries.clear()
