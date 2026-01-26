"""
Telemetry Repository interface — Repository Pattern.

Defines the contract for persisting and querying telemetry events.
The domain layer depends only on this abstraction; concrete
implementations live in the infrastructure layer.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from src.domain.entities.telemetry_event import TelemetryEvent


class TelemetryRepository(ABC):
    """Abstract repository for telemetry event persistence."""

    @abstractmethod
    async def save(self, event: TelemetryEvent) -> None:
        """Persist a single telemetry event."""

    @abstractmethod
    async def save_batch(self, events: list[TelemetryEvent]) -> None:
        """Persist a batch of telemetry events."""

    @abstractmethod
    async def find_by_id(self, event_id: str) -> TelemetryEvent | None:
        """Retrieve a telemetry event by its unique ID."""

    @abstractmethod
    async def find_by_source(
        self, source: str, limit: int = 100
    ) -> list[TelemetryEvent]:
        """Retrieve recent events from a specific source."""

    @abstractmethod
    async def find_by_time_range(
        self, start: datetime, end: datetime, limit: int = 1000
    ) -> list[TelemetryEvent]:
        """Retrieve events within a time range."""

    @abstractmethod
    async def count(self) -> int:
        """Return the total number of stored events."""

    @abstractmethod
    async def delete_before(self, cutoff: datetime) -> int:
        """Delete events older than the cutoff. Returns count deleted."""
