"""
Error Budget Tracker — Domain Service.

Tracks error budget consumption over rolling windows and provides
burn-rate alerts. Pure domain logic — no infrastructure dependencies.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import NamedTuple


class BudgetSnapshot(NamedTuple):
    """Point-in-time error budget state."""

    timestamp: datetime
    consumed_fraction: float  # 0.0 – 1.0+
    remaining_fraction: float
    is_exhausted: bool
    burn_rate: float  # events/minute error rate


@dataclass(slots=True)
class ErrorBudgetTracker:
    """
    Tracks error budget consumption over a sliding window.

    Usage:
        tracker = ErrorBudgetTracker(slo_target=0.999, window_minutes=43_200)
        tracker.record_event(is_good=True)
        tracker.record_event(is_good=False)
        snapshot = tracker.snapshot()
    """

    slo_target: float
    window_minutes: int = 43_200  # 30 days
    _events: deque[tuple[datetime, bool]] = field(default_factory=deque)
    _total: int = 0
    _bad: int = 0

    def __post_init__(self) -> None:
        if not 0.0 < self.slo_target <= 1.0:
            raise ValueError(f"SLO target must be in (0, 1], got {self.slo_target}")

    def record_event(self, is_good: bool, timestamp: datetime | None = None) -> None:
        """Record a single event as good or bad."""
        ts = timestamp or datetime.now(timezone.utc)
        self._events.append((ts, is_good))
        self._total += 1
        if not is_good:
            self._bad += 1
        self._evict_old(ts)

    def _evict_old(self, now: datetime) -> None:
        """Remove events that have fallen outside the rolling window."""
        from datetime import timedelta

        cutoff = now - timedelta(minutes=self.window_minutes)
        while self._events and self._events[0][0] < cutoff:
            _, was_good = self._events.popleft()
            self._total -= 1
            if not was_good:
                self._bad -= 1

    def snapshot(self) -> BudgetSnapshot:
        """Compute current error budget state."""
        now = datetime.now(timezone.utc)
        self._evict_old(now)

        if self._total == 0:
            return BudgetSnapshot(
                timestamp=now,
                consumed_fraction=0.0,
                remaining_fraction=1.0,
                is_exhausted=False,
                burn_rate=0.0,
            )

        error_budget = 1.0 - self.slo_target  # e.g., 0.001 for 99.9 %
        actual_error_rate = self._bad / self._total
        consumed = actual_error_rate / error_budget if error_budget > 0 else 0.0
        remaining = max(0.0, 1.0 - consumed)

        # Burn rate: errors per minute over the window
        if self._events:
            span = (now - self._events[0][0]).total_seconds() / 60.0
            burn_rate = self._bad / span if span > 0 else 0.0
        else:
            burn_rate = 0.0

        return BudgetSnapshot(
            timestamp=now,
            consumed_fraction=consumed,
            remaining_fraction=remaining,
            is_exhausted=consumed >= 1.0,
            burn_rate=burn_rate,
        )

    @property
    def event_count(self) -> int:
        return self._total

    @property
    def bad_event_count(self) -> int:
        return self._bad

    def reset(self) -> None:
        """Clear all recorded events."""
        self._events.clear()
        self._total = 0
        self._bad = 0
