"""
Processing Engine — High-performance async event processor.

Manages the priority queue, backpressure control, dead-letter routing,
and throughput optimization for the telemetry pipeline.
"""

from __future__ import annotations

import asyncio
import structlog
import time

from src.domain.entities.telemetry_event import TelemetryEvent
from src.domain.entities.metric_point import MetricPoint
from src.domain.interfaces.metric_subscriber import MetricPublisher
from src.infrastructure.data_structures.priority_queue import PriorityQueue
from src.infrastructure.data_structures.dead_letter_queue import DeadLetterQueue
from src.infrastructure.data_structures.token_bucket import TokenBucket

logger = structlog.get_logger(__name__)


class ProcessingEngine:
    """
    Async processing engine with production-grade features:

      - Priority queue (min-heap) for event ordering
      - Backpressure control via queue utilization thresholds
      - Dead-letter queue for failed events
      - Token bucket rate limiting
      - Throughput and latency tracking
    """

    def __init__(
        self,
        publisher: MetricPublisher,
        queue_capacity: int = 100_000,
        batch_size: int = 256,
        rate_limit_rps: float = 5000.0,
        rate_limit_capacity: int = 10_000,
        max_retries: int = 3,
        backpressure_threshold: float = 0.8,
    ) -> None:
        self._publisher = publisher
        self._queue: PriorityQueue[TelemetryEvent] = PriorityQueue(queue_capacity)
        self._dlq: DeadLetterQueue[TelemetryEvent] = DeadLetterQueue(max_retries)
        self._rate_limiter = TokenBucket(rate_limit_capacity, rate_limit_rps)
        self._batch_size = batch_size
        self._backpressure_threshold = backpressure_threshold

        # Metrics
        self._processed = 0
        self._dropped = 0
        self._total_latency_ms = 0.0
        self._running = False

    async def enqueue(self, event: TelemetryEvent) -> bool:
        """
        Enqueue an event for processing.
        Returns False if backpressure rejects the event.
        """
        if self._queue.utilization >= self._backpressure_threshold:
            if event.priority.value > 1:  # Only drop LOW/MEDIUM
                self._dropped += 1
                logger.warning(
                    "backpressure_drop",
                    event_id=event.id,
                    queue_util=f"{self._queue.utilization:.2f}",
                )
                return False

        success = self._queue.push(event)
        if not success:
            self._dropped += 1
        return success

    async def process_loop(self) -> None:
        """Main processing loop — runs until stopped."""
        self._running = True
        logger.info("processing_engine_started")

        while self._running:
            batch = self._queue.pop_batch(self._batch_size)
            if not batch:
                await asyncio.sleep(0.01)  # Avoid busy-wait
                continue

            for event in batch:
                if not self._rate_limiter.consume():
                    # Re-enqueue if rate limited
                    self._queue.push(event)
                    await asyncio.sleep(0.001)
                    continue

                await self._process_event(event)

    async def _process_event(self, event: TelemetryEvent) -> None:
        """Process a single event: transform → publish → track."""
        start = time.monotonic()
        try:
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
            await self._publisher.publish(metric)
            self._processed += 1

            elapsed_ms = (time.monotonic() - start) * 1000
            self._total_latency_ms += elapsed_ms

        except Exception as exc:
            self._dlq.enqueue(event, str(exc))
            logger.error(
                "event_processing_failed",
                event_id=event.id,
                error=str(exc),
            )

    def stop(self) -> None:
        self._running = False

    @property
    def stats(self) -> dict[str, float | int]:
        avg_latency = (
            self._total_latency_ms / self._processed
            if self._processed > 0
            else 0.0
        )
        return {
            "processed": self._processed,
            "dropped": self._dropped,
            "queue_size": self._queue.size,
            "queue_utilization": round(self._queue.utilization, 4),
            "dlq_size": self._dlq.size,
            "dlq_permanent_failures": self._dlq.permanent_failure_count,
            "avg_latency_ms": round(avg_latency, 3),
            "rate_limiter_utilization": round(self._rate_limiter.utilization, 4),
        }
