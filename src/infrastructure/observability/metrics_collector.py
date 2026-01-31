"""
Metrics Collector — Observer Pattern + Prometheus integration.

Subscribes to metric events and exposes them as Prometheus counters,
histograms, and gauges.
"""

from __future__ import annotations

import structlog
from prometheus_client import Counter, Gauge, Histogram

from src.domain.entities.metric_point import MetricPoint
from src.domain.interfaces.metric_subscriber import MetricPublisher, MetricSubscriber

logger = structlog.get_logger(__name__)


class PrometheusMetricsCollector(MetricSubscriber):
    """
    Observer that translates MetricPoints into Prometheus metrics.

    Auto-creates counters, histograms, and gauges per metric name.
    """

    def __init__(self) -> None:
        self._counters: dict[str, Counter] = {}
        self._histograms: dict[str, Histogram] = {}
        self._gauges: dict[str, Gauge] = {}

        # Pre-register core platform metrics
        self._events_total = Counter(
            "telemetry_events_total",
            "Total telemetry events received",
            ["source", "priority"],
        )
        self._processing_latency = Histogram(
            "telemetry_processing_seconds",
            "Telemetry event processing latency",
            buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
        )
        self._queue_size = Gauge("processing_queue_size", "Current processing queue depth")
        self._error_rate = Gauge("error_rate", "Current error rate")
        self._active_streams = Gauge("active_telemetry_streams", "Active telemetry streams")

    @property
    def subscriber_name(self) -> str:
        return "PrometheusMetricsCollector"

    async def on_metric(self, metric: MetricPoint) -> None:
        """Record a metric point into Prometheus."""
        self._events_total.labels(
            source=metric.source,
            priority=metric.labels.get("priority", "UNKNOWN"),
        ).inc()

        # Create or update a gauge for the metric name
        gauge = self._get_or_create_gauge(metric.name)
        gauge.set(metric.value)

    async def on_error(self, error: Exception) -> None:
        logger.error("metrics_collector_error", error=str(error))

    def _get_or_create_gauge(self, name: str) -> Gauge:
        safe_name = name.replace(".", "_").replace("-", "_")
        if safe_name not in self._gauges:
            self._gauges[safe_name] = Gauge(
                f"telemetry_{safe_name}",
                f"Telemetry gauge for {name}",
            )
        return self._gauges[safe_name]

    def record_latency(self, seconds: float) -> None:
        self._processing_latency.observe(seconds)

    def set_queue_size(self, size: int) -> None:
        self._queue_size.set(size)

    def set_error_rate(self, rate: float) -> None:
        self._error_rate.set(rate)

    def set_active_streams(self, count: int) -> None:
        self._active_streams.set(count)


class MetricEventBus(MetricPublisher):
    """
    Observer-pattern publisher that broadcasts metrics to all subscribers.
    """

    def __init__(self) -> None:
        self._subscribers: list[MetricSubscriber] = []

    def subscribe(self, subscriber: MetricSubscriber) -> None:
        if subscriber not in self._subscribers:
            self._subscribers.append(subscriber)
            logger.info("subscriber_added", name=subscriber.subscriber_name)

    def unsubscribe(self, subscriber: MetricSubscriber) -> None:
        self._subscribers = [s for s in self._subscribers if s is not subscriber]

    async def publish(self, metric: MetricPoint) -> None:
        for sub in self._subscribers:
            try:
                await sub.on_metric(metric)
            except Exception as exc:
                await sub.on_error(exc)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)
