"""
Process Telemetry — Application Use Case.

Dequeues telemetry events from the priority queue, applies processing
strategies, publishes metrics, and handles dead-letter routing.
"""

from __future__ import annotations

import structlog
import time

from src.domain.entities.metric_point import MetricPoint
from src.domain.entities.telemetry_event import TelemetryEvent
from src.domain.interfaces.metric_subscriber import MetricPublisher

logger = structlog.get_logger(__name__)


class ProcessTelemetryUseCase:
    """
    Processes telemetry events from the priority queue.

    Responsibilities:
      1. Dequeue from priority queue respecting priority ordering.
      2. Apply configured processing strategies.
      3. Publish resulting metrics via the Observer pattern.
      4. Log failed events to the dead-letter queue.
    """

    def __init__(
        self,
        metric_publisher: MetricPublisher,
        max_retries: int = 3,
        timeout_seconds: float = 5.0,
    ) -> None:
        self._publisher = metric_publisher
        self._max_retries = max_retries
        self._timeout = timeout_seconds
        self._processed_count = 0
        self._failed_count = 0

    async def execute(self, event: TelemetryEvent) -> MetricPoint | None:
        """
        Process a single telemetry event.

        Returns:
            MetricPoint if processing succeeds; None if routed to DLQ.
        """
        start = time.monotonic()

        try:
            # Check for stale events
            if event.is_stale(self._timeout * 10):
                logger.warning(
                    "stale_event_discarded",
                    event_id=event.id,
                    age_seconds=(time.monotonic() - start),
                )
                self._failed_count += 1
                return None

            # Transform event to metric point
            metric = MetricPoint(
                source=event.source,
                name=event.metric_name,
                value=event.value,
                timestamp=event.timestamp,
                labels={
                    "priority": event.priority.name,
                    "correlation_id": str(event.correlation_id),
                },
            )

            # Publish to all subscribers
            await self._publisher.publish(metric)
            self._processed_count += 1

            elapsed_ms = (time.monotonic() - start) * 1000
            logger.debug(
                "telemetry_processed",
                event_id=event.id,
                elapsed_ms=round(elapsed_ms, 2),
            )
            return metric

        except Exception as exc:
            self._failed_count += 1
            logger.error(
                "telemetry_processing_failed",
                event_id=event.id,
                error=str(exc),
                retry_count=event.retry_count,
            )
            return None

    @property
    def stats(self) -> dict[str, int]:
        return {
            "processed": self._processed_count,
            "failed": self._failed_count,
        }
