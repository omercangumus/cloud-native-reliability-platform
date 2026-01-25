"""
ServiceLevelObjective entity.

Defines an SLO target, tracks compliance via SLI measurements,
and computes remaining error budget over rolling windows.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Any


class SLIType(Enum):
    """Types of Service Level Indicators."""

    AVAILABILITY = auto()
    LATENCY = auto()
    ERROR_RATE = auto()
    THROUGHPUT = auto()


@dataclass(slots=True)
class ServiceLevelObjective:
    """
    SLO definition with target, window, and budget tracking.

    Example:
        slo = ServiceLevelObjective(
            name="API Availability",
            sli_type=SLIType.AVAILABILITY,
            target=0.999,          # 99.9 %
            window_hours=720,      # 30 days
        )
    """

    name: str
    sli_type: SLIType
    target: float  # e.g., 0.999 for 99.9 %
    window_hours: int = 720  # rolling window
    description: str = ""
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def __post_init__(self) -> None:
        if not 0.0 < self.target <= 1.0:
            raise ValueError(f"SLO target must be in (0, 1], got {self.target}")
        if self.window_hours <= 0:
            raise ValueError(f"Window must be positive, got {self.window_hours}")

    @property
    def error_budget_fraction(self) -> float:
        """Maximum fraction of requests/time that may be 'bad'."""
        return 1.0 - self.target

    def remaining_error_budget(self, current_sli: float) -> float:
        """
        Compute remaining error budget as a fraction of total.

        Returns:
            Positive = budget remaining; negative = budget exhausted.

        Example:
            target=0.999, current_sli=0.998
            → error_budget=0.001, consumed=0.002
            → remaining = (0.001 - 0.002) / 0.001 = -1.0   (100 % over-consumed)
        """
        consumed = 1.0 - current_sli
        budget = self.error_budget_fraction
        if budget == 0:
            return 0.0
        return (budget - consumed) / budget

    def is_breached(self, current_sli: float) -> bool:
        """Whether the current SLI violates this SLO."""
        return current_sli < self.target

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "sli_type": self.sli_type.name,
            "target": self.target,
            "window_hours": self.window_hours,
            "error_budget_fraction": self.error_budget_fraction,
            "description": self.description,
        }
