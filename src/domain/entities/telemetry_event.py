"""
TelemetryEvent entity.

Core domain entity representing a single telemetry data point
emitted by a monitored service or simulated stream.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from src.domain.value_objects.correlation_id import CorrelationId
from src.domain.value_objects.event_priority import EventPriority


@dataclass(slots=True)
class TelemetryEvent:
    """
    Immutable telemetry event emitted by a stream source.

    Comparable by priority for min-heap ordering: lower priority value = higher urgency.
    """

    source: str
    metric_name: str
    value: float
    priority: EventPriority = EventPriority.MEDIUM
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: CorrelationId = field(default_factory=CorrelationId.generate)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = field(default_factory=dict)
    retry_count: int = 0

    # ── Heap ordering ────────────────────────────────────────────
    def __lt__(self, other: object) -> bool:
        if not isinstance(other, TelemetryEvent):
            return NotImplemented
        if self.priority != other.priority:
            return self.priority < other.priority
        return self.timestamp < other.timestamp

    def __le__(self, other: object) -> bool:
        if not isinstance(other, TelemetryEvent):
            return NotImplemented
        return self == other or self < other

    # ── Domain behaviour ─────────────────────────────────────────
    def increment_retry(self) -> TelemetryEvent:
        """Return a copy with incremented retry count."""
        return TelemetryEvent(
            source=self.source,
            metric_name=self.metric_name,
            value=self.value,
            priority=self.priority,
            id=self.id,
            correlation_id=self.correlation_id,
            timestamp=self.timestamp,
            metadata=dict(self.metadata),
            retry_count=self.retry_count + 1,
        )

    def is_stale(self, max_age_seconds: float) -> bool:
        """Check if the event has exceeded its maximum processing age."""
        age = (datetime.now(timezone.utc) - self.timestamp).total_seconds()
        return age > max_age_seconds

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "metric_name": self.metric_name,
            "value": self.value,
            "priority": self.priority.name,
            "correlation_id": str(self.correlation_id),
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
            "retry_count": self.retry_count,
        }
