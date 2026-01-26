"""
SLO Calculator — Domain Service.

Pure business logic for computing Service Level Indicators (SLIs)
from raw metric data. Contains no infrastructure dependencies.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SLIResult:
    """Computed Service Level Indicator values."""

    availability: float          # fraction of successful events
    total_events: int
    good_events: int
    bad_events: int
    error_rate: float            # 1 - availability
    latency_p50_ms: float
    latency_p95_ms: float
    latency_p99_ms: float


class SLOCalculator:
    """
    Computes SLIs from raw event/latency data.

    - Availability = good_events / total_events
    - Error rate = 1 - availability
    - Latency percentiles via sorted-array interpolation
    """

    @staticmethod
    def compute_sli(
        total_events: int,
        good_events: int,
        latencies_ms: list[float],
    ) -> SLIResult:
        """
        Compute SLI from event counts and latency observations.

        Args:
            total_events: Total number of events in the window.
            good_events: Number of successful (non-error) events.
            latencies_ms: End-to-end latencies in milliseconds.

        Returns:
            SLIResult with availability, error rate, and percentiles.
        """
        if total_events == 0:
            return SLIResult(
                availability=1.0,
                total_events=0,
                good_events=0,
                bad_events=0,
                error_rate=0.0,
                latency_p50_ms=0.0,
                latency_p95_ms=0.0,
                latency_p99_ms=0.0,
            )

        availability = good_events / total_events
        bad_events = total_events - good_events
        error_rate = bad_events / total_events

        p50 = SLOCalculator._percentile(latencies_ms, 50)
        p95 = SLOCalculator._percentile(latencies_ms, 95)
        p99 = SLOCalculator._percentile(latencies_ms, 99)

        return SLIResult(
            availability=availability,
            total_events=total_events,
            good_events=good_events,
            bad_events=bad_events,
            error_rate=error_rate,
            latency_p50_ms=p50,
            latency_p95_ms=p95,
            latency_p99_ms=p99,
        )

    @staticmethod
    def _percentile(data: list[float], pct: float) -> float:
        """Compute the p-th percentile using linear interpolation."""
        if not data:
            return 0.0
        sorted_data = sorted(data)
        n = len(sorted_data)
        if n == 1:
            return sorted_data[0]

        # Linear interpolation between closest ranks
        rank = (pct / 100.0) * (n - 1)
        lower = int(math.floor(rank))
        upper = int(math.ceil(rank))
        if lower == upper:
            return sorted_data[lower]

        fraction = rank - lower
        return sorted_data[lower] + fraction * (sorted_data[upper] - sorted_data[lower])

    @staticmethod
    def compute_histogram_buckets(
        latencies_ms: list[float],
        boundaries: list[float] | None = None,
    ) -> dict[str, int]:
        """
        Bucket latencies into histogram ranges (Prometheus-style).

        Default boundaries: [5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, +Inf]
        """
        if boundaries is None:
            boundaries = [5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000]

        buckets: dict[str, int] = {}
        sorted_boundaries = sorted(boundaries)

        for b in sorted_boundaries:
            label = f"le_{b}"
            buckets[label] = sum(1 for v in latencies_ms if v <= b)

        buckets["le_inf"] = len(latencies_ms)
        return buckets
