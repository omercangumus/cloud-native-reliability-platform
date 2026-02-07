"""
Ingest Telemetry — Application Use Case.

Validates, enriches, and routes incoming telemetry events
into the processing pipeline.
"""

from __future__ import annotations

import structlog

from src.domain.entities.telemetry_event import TelemetryEvent
from src.domain.interfaces.telemetry_repository import TelemetryRepository
from src.domain.value_objects.correlation_id import CorrelationId

logger = structlog.get_logger(__name__)


class IngestTelemetryUseCase:
    """
    Orchestrates telemetry event ingestion.

    Responsibilities:
      1. Validate event integrity.
      2. Enrich with correlation ID if missing.
      3. Persist to repository.
      4. Enqueue for downstream processing.
    """

    def __init__(
        self,
        repository: TelemetryRepository,
        enqueue_callback: EnqueueCallback | None = None,
    ) -> None:
        self._repository = repository
        self._enqueue = enqueue_callback

    async def execute(self, event: TelemetryEvent) -> TelemetryEvent:
        """Ingest a single telemetry event."""
        if not event.correlation_id:
            event.correlation_id = CorrelationId.generate()

        self._validate(event)

        await self._repository.save(event)

        if self._enqueue is not None:
            await self._enqueue(event)

        logger.info(
            "telemetry_ingested",
            event_id=event.id,
            source=event.source,
            metric=event.metric_name,
            priority=event.priority.name,
            correlation_id=str(event.correlation_id),
        )
        return event

    async def execute_batch(self, events: list[TelemetryEvent]) -> int:
        """Ingest a batch of telemetry events. Returns count ingested."""
        for ev in events:
            if not ev.correlation_id:
                ev.correlation_id = CorrelationId.generate()
            self._validate(ev)

        await self._repository.save_batch(events)

        if self._enqueue is not None:
            for ev in events:
                await self._enqueue(ev)

        logger.info("telemetry_batch_ingested", count=len(events))
        return len(events)

    @staticmethod
    def _validate(event: TelemetryEvent) -> None:
        if not event.source:
            raise ValueError("TelemetryEvent source must not be empty")
        if not event.metric_name:
            raise ValueError("TelemetryEvent metric_name must not be empty")


# Type alias for the callback
from typing import Callable, Awaitable

EnqueueCallback = Callable[[TelemetryEvent], Awaitable[None]]
