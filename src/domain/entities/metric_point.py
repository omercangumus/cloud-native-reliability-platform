"""
MetricPoint entity.

Represents a single time-series metric data point used for
SLO evaluation, anomaly detection, and Prometheus export.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True, slots=True)
class MetricPoint:
    """Immutable metric observation at a point in time."""

    source: str
    name: str
    value: float
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    labels: dict[str, str] = field(default_factory=dict)

    def with_label(self, key: str, value: str) -> MetricPoint:
        """Return a new MetricPoint with an additional label."""
        new_labels = dict(self.labels)
        new_labels[key] = value
        return MetricPoint(
            source=self.source,
            name=self.name,
            value=self.value,
            timestamp=self.timestamp,
            labels=new_labels,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "name": self.name,
            "value": self.value,
            "timestamp": self.timestamp.isoformat(),
            "labels": self.labels,
        }
