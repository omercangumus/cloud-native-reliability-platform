"""
Anomaly Detector interface — Strategy Pattern.

Each detector algorithm implements this interface with its own strategy
for identifying anomalous metric values. The application use case can
swap strategies at runtime without modifying business logic.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone

from src.domain.value_objects.severity_level import SeverityLevel


@dataclass(frozen=True, slots=True)
class AnomalyResult:
    """Result of an anomaly detection check."""

    is_anomaly: bool
    score: float  # How anomalous (e.g., z-score magnitude)
    severity: SeverityLevel = SeverityLevel.INFO
    detector_name: str = ""
    message: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def is_actionable(self) -> bool:
        return self.is_anomaly and self.severity.is_actionable


class AnomalyDetector(ABC):
    """Abstract anomaly detection strategy."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable name of the detector."""

    @abstractmethod
    def detect(self, values: list[float]) -> AnomalyResult:
        """
        Analyse a series of metric values and determine anomaly status.

        Args:
            values: Chronologically ordered metric observations.
                    The last element is the candidate for anomaly.

        Returns:
            AnomalyResult with score and severity.
        """

    @abstractmethod
    def reset(self) -> None:
        """Reset internal state (if any)."""
