"""
Unit tests for infrastructure components — resilience, AIOps, MLOps.
"""

from __future__ import annotations

import asyncio
import math
import time

import pytest

from src.infrastructure.aiops.advanced import DriftDetector, LogClusterer, ThresholdAdjuster
from src.infrastructure.aiops.detectors import (
    MovingAverageDetector,
    SlidingWindowVarianceDetector,
    ZScoreDetector,
)
from src.infrastructure.resilience.circuit_breaker import CircuitBreaker, CircuitState
from src.infrastructure.resilience.rate_limiter import RateLimiter
from src.infrastructure.resilience.retry_handler import RetryExhaustedError, RetryHandler


# ── Circuit Breaker ──────────────────────────────────────────
class TestCircuitBreaker:
    def test_starts_closed(self) -> None:
        cb = CircuitBreaker(failure_threshold=3)
        assert cb.state is CircuitState.CLOSED

    def test_opens_after_threshold(self) -> None:
        cb = CircuitBreaker(failure_threshold=3)
        for _ in range(3):
            cb.record_failure()
        assert cb.state is CircuitState.OPEN

    def test_rejects_when_open(self) -> None:
        cb = CircuitBreaker(failure_threshold=1)
        cb.record_failure()
        assert not cb.allow_request()

    def test_half_open_after_timeout(self) -> None:
        cb = CircuitBreaker(failure_threshold=1, recovery_timeout_seconds=0.01)
        cb.record_failure()
        time.sleep(0.02)
        assert cb.state is CircuitState.HALF_OPEN

    def test_closes_after_successful_probes(self) -> None:
        cb = CircuitBreaker(failure_threshold=1, recovery_timeout_seconds=0.01, half_open_max_calls=2)
        cb.record_failure()
        time.sleep(0.02)
        assert cb.allow_request()  # HALF_OPEN
        cb.record_success()
        cb.record_success()
        assert cb.state is CircuitState.CLOSED

    def test_force_open_and_close(self) -> None:
        cb = CircuitBreaker()
        cb.force_open()
        assert cb.state is CircuitState.OPEN
        cb.force_close()
        assert cb.state is CircuitState.CLOSED


# ── Rate Limiter ─────────────────────────────────────────────
class TestRateLimiter:
    def test_global_limit(self) -> None:
        limiter = RateLimiter(global_rps=1.0, global_capacity=3)
        assert limiter.allow() is True
        assert limiter.allow() is True
        assert limiter.allow() is True
        assert limiter.allow() is False

    def test_per_client(self) -> None:
        limiter = RateLimiter(global_rps=10000, global_capacity=10000, per_client_rps=1, per_client_capacity=2)
        assert limiter.allow("client-1") is True
        assert limiter.allow("client-1") is True
        assert limiter.allow("client-1") is False
        assert limiter.allow("client-2") is True  # Different client


# ── Retry Handler ────────────────────────────────────────────
class TestRetryHandler:
    @pytest.mark.asyncio
    async def test_succeeds_on_first_try(self) -> None:
        handler = RetryHandler(max_retries=3)

        async def succeed() -> str:
            return "ok"

        result = await handler.execute(succeed)
        assert result == "ok"

    @pytest.mark.asyncio
    async def test_retries_then_succeeds(self) -> None:
        handler = RetryHandler(max_retries=3, base_delay_seconds=0.01)
        counter = {"attempts": 0}

        async def flaky() -> str:
            counter["attempts"] += 1
            if counter["attempts"] < 3:
                raise ValueError("transient")
            return "ok"

        result = await handler.execute(flaky)
        assert result == "ok"
        assert counter["attempts"] == 3

    @pytest.mark.asyncio
    async def test_exhaustion_raises(self) -> None:
        handler = RetryHandler(max_retries=2, base_delay_seconds=0.01)

        async def always_fail() -> str:
            raise RuntimeError("permanent")

        with pytest.raises(RetryExhaustedError):
            await handler.execute(always_fail)


# ── Z-Score Detector ─────────────────────────────────────────
class TestZScoreDetector:
    def test_normal_values_no_anomaly(self) -> None:
        detector = ZScoreDetector(threshold=3.0)
        # Add small variance to avoid std_dev=0 logic
        values = [50.0 + (i % 2) * 0.1 for i in range(50)]
        result = detector.detect(values)
        assert not result.is_anomaly

    def test_spike_detected(self) -> None:
        detector = ZScoreDetector(threshold=3.0)
        # Add small variance to history so std_dev > 0
        values = [50.0 + (i % 2) * 0.1 for i in range(50)] + [200.0]
        result = detector.detect(values)
        assert result.is_anomaly
        assert result.score > 3.0


# ── Moving Average Detector ──────────────────────────────────
class TestMovingAverageDetector:
    def test_stable_no_anomaly(self) -> None:
        detector = MovingAverageDetector(window=20, deviation_factor=2.5)
        # Periodic but predictable
        values = [50.0 + (i % 5) for i in range(30)]
        result = detector.detect(values)
        assert not result.is_anomaly


# ── Drift Detector ───────────────────────────────────────────
class TestDriftDetector:
    def test_no_drift_same_distribution(self) -> None:
        detector = DriftDetector(num_bins=5)
        data = [float(i) for i in range(100)]
        detector.set_reference(data)
        is_drift, psi = detector.detect_drift(data)
        assert not is_drift
        assert psi < 0.1

    def test_drift_different_distribution(self) -> None:
        detector = DriftDetector(num_bins=5, threshold=0.1)
        ref = [float(i) for i in range(100)]  # Uniform distribution
        # Shifted distribution shape (impulse/peaked) to ensure PSI diff
        # since implementation normalizes ranges, meaningful drift is shape change
        shifted = [500.0] * 100 
        detector.set_reference(ref)
        is_drift, psi = detector.detect_drift(shifted)
        assert is_drift


# ── Log Clusterer ────────────────────────────────────────────
class TestLogClusterer:
    def test_similar_logs_same_cluster(self) -> None:
        clusterer = LogClusterer(similarity_threshold=0.5)
        id1 = clusterer.add_log("ERROR: connection timeout to host 10.0.0.1 port 5432")
        id2 = clusterer.add_log("ERROR: connection timeout to host 10.0.0.2 port 5432")
        assert id1 == id2

    def test_different_logs_different_clusters(self) -> None:
        clusterer = LogClusterer(similarity_threshold=0.7)
        id1 = clusterer.add_log("ERROR: connection timeout to host")
        id2 = clusterer.add_log("INFO: application started successfully on port 8000")
        assert id1 != id2


# ── Threshold Adjuster ───────────────────────────────────────
class TestThresholdAdjuster:
    def test_threshold_computation(self) -> None:
        adjuster = ThresholdAdjuster(percentile=95.0, margin_factor=1.1, min_samples=10)
        for i in range(100):
            adjuster.update(float(i))
        threshold = adjuster.compute_threshold()
        assert threshold is not None
        assert threshold > 90.0
