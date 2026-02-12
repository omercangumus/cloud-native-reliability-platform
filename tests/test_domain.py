"""
Unit tests for domain layer — entities, value objects, and services.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from src.domain.entities.alert import Alert, AlertStatus
from src.domain.entities.metric_point import MetricPoint
from src.domain.entities.slo import SLIType, ServiceLevelObjective
from src.domain.entities.telemetry_event import TelemetryEvent
from src.domain.services.error_budget_tracker import ErrorBudgetTracker
from src.domain.services.slo_calculator import SLOCalculator
from src.domain.value_objects.correlation_id import CorrelationId
from src.domain.value_objects.event_priority import EventPriority
from src.domain.value_objects.severity_level import SeverityLevel
from src.domain.value_objects.time_window import TimeWindow


# ── Value Objects ────────────────────────────────────────────
class TestCorrelationId:
    def test_generate(self) -> None:
        cid = CorrelationId.generate()
        assert cid.value is not None
        uuid.UUID(str(cid))  # Validates UUID format

    def test_from_string(self) -> None:
        raw = str(uuid.uuid4())
        cid = CorrelationId.from_string(raw)
        assert str(cid) == raw

    def test_equality(self) -> None:
        raw = str(uuid.uuid4())
        a = CorrelationId.from_string(raw)
        b = CorrelationId.from_string(raw)
        assert a == b


class TestEventPriority:
    def test_ordering(self) -> None:
        assert EventPriority.CRITICAL.value < EventPriority.HIGH.value
        assert EventPriority.HIGH.value < EventPriority.MEDIUM.value
        assert EventPriority.MEDIUM.value < EventPriority.LOW.value


class TestTimeWindow:
    def test_duration(self) -> None:
        now = datetime.now(timezone.utc)
        tw = TimeWindow(start=now, end=now + timedelta(hours=1))
        assert tw.duration == timedelta(hours=1)

    def test_contains(self) -> None:
        now = datetime.now(timezone.utc)
        tw = TimeWindow(start=now, end=now + timedelta(hours=1))
        assert tw.contains(now + timedelta(minutes=30))
        assert not tw.contains(now + timedelta(hours=2))


# ── Entities ─────────────────────────────────────────────────
class TestTelemetryEvent:
    def test_creation(self) -> None:
        event = TelemetryEvent(
            source="node-001",
            metric_name="cpu_usage",
            value=75.5,
            priority=EventPriority.HIGH,
        )
        assert event.source == "node-001"
        assert event.value == 75.5
        assert event.retry_count == 0

    def test_heap_ordering(self) -> None:
        high = TelemetryEvent(source="a", metric_name="m", value=1, priority=EventPriority.HIGH)
        low = TelemetryEvent(source="b", metric_name="m", value=1, priority=EventPriority.LOW)
        assert high < low

    def test_to_dict(self) -> None:
        event = TelemetryEvent(source="s", metric_name="m", value=42.0, priority=EventPriority.MEDIUM)
        d = event.to_dict()
        assert d["source"] == "s"
        assert d["value"] == 42.0
        assert "id" in d


class TestMetricPoint:
    def test_immutability(self) -> None:
        mp = MetricPoint(source="s", name="n", value=1.0, timestamp=datetime.now(timezone.utc))
        with pytest.raises(AttributeError):
            mp.value = 2.0  # type: ignore[misc]

    def test_with_labels(self) -> None:
        mp = MetricPoint(source="s", name="n", value=1.0, timestamp=datetime.now(timezone.utc))
        mp2 = mp.with_label(key="env", value="prod")
        assert mp2.labels["env"] == "prod"
        assert "env" not in mp.labels  # Original unchanged


class TestAlert:
    def test_lifecycle(self) -> None:
        alert = Alert(
            severity=SeverityLevel.WARNING,
            source="node-001",
            message="CPU > 90%",
        )
        assert alert.status is AlertStatus.FIRING
        assert alert.is_actionable

        alert.acknowledge()
        assert alert.status is AlertStatus.ACKNOWLEDGED

        alert.resolve()
        assert alert.status is AlertStatus.RESOLVED
        assert not alert.is_actionable


class TestSLO:
    def test_compliance_check(self) -> None:
        slo = ServiceLevelObjective(
            name="Availability",
            sli_type=SLIType.AVAILABILITY,
            target=0.999,
            window_hours=720,
        )
        # 99.95% is > 99.9%, so NOT breached (which means compliant)
        assert not slo.is_breached(0.9995)
        # 99.8% is < 99.9%, so breached
        assert slo.is_breached(0.998)

    def test_error_budget(self) -> None:
        slo = ServiceLevelObjective(
            name="Availability",
            sli_type=SLIType.AVAILABILITY,
            target=0.999,
            window_hours=720,
        )
        assert slo.error_budget_fraction == pytest.approx(0.001)


# ── Domain Services ──────────────────────────────────────────
class TestSLOCalculator:
    def test_compute_sli(self) -> None:
        # Provide empty latencies since we calculate availability
        sli = SLOCalculator.compute_sli(total_events=10000, good_events=9990, latencies_ms=[])
        assert sli.availability == pytest.approx(0.999)
        assert sli.error_rate == pytest.approx(0.001)

    def test_percentile(self) -> None:
        data = list(range(1, 101))  # 1 to 100
        # Accessing protected member _percentile for testing
        p99 = SLOCalculator._percentile(data, 99.0)
        assert p99 == pytest.approx(99.0, abs=1.0)

    def test_histogram_buckets(self) -> None:
        data = [10.0, 50.0, 100.0, 500.0, 1000.0]
        buckets = SLOCalculator.compute_histogram_buckets(data)
        assert len(buckets) > 0
        assert all(b >= 0 for _, b in buckets.items())


class TestErrorBudgetTracker:
    def test_budget_tracking(self) -> None:
        tracker = ErrorBudgetTracker(slo_target=0.999, window_minutes=60)
        for _ in range(999):
            tracker.record_event(is_good=True)
        tracker.record_event(is_good=False)

        snapshot = tracker.snapshot()
        assert snapshot.consumed_fraction > 0
        assert snapshot.remaining_fraction <= 1.0
