"""
Alert entity.

Represents an operational alert raised by anomaly detection,
SLO breach, or chaos engineering events.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Any

from src.domain.value_objects.correlation_id import CorrelationId
from src.domain.value_objects.severity_level import SeverityLevel


class AlertStatus(Enum):
    """Lifecycle status of an alert."""

    FIRING = auto()
    ACKNOWLEDGED = auto()
    RESOLVED = auto()


@dataclass(slots=True)
class Alert:
    """Operational alert with lifecycle management."""

    severity: SeverityLevel
    message: str
    source: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    correlation_id: CorrelationId = field(default_factory=CorrelationId.generate)
    status: AlertStatus = AlertStatus.FIRING
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def acknowledge(self) -> None:
        """Mark this alert as acknowledged by an operator or automation."""
        if self.status is AlertStatus.FIRING:
            self.status = AlertStatus.ACKNOWLEDGED

    def resolve(self) -> None:
        """Mark this alert as resolved."""
        self.status = AlertStatus.RESOLVED
        self.resolved_at = datetime.now(timezone.utc)

    @property
    def is_actionable(self) -> bool:
        return self.status is AlertStatus.FIRING and self.severity.is_actionable

    @property
    def duration_seconds(self) -> float | None:
        if self.resolved_at is None:
            return None
        return (self.resolved_at - self.created_at).total_seconds()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "severity": self.severity.name,
            "message": self.message,
            "source": self.source,
            "status": self.status.name,
            "correlation_id": str(self.correlation_id),
            "created_at": self.created_at.isoformat(),
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "metadata": self.metadata,
        }
