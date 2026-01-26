"""
Severity Level value object.

Used to classify alerts and anomalies by their operational impact.
"""

from __future__ import annotations

from enum import IntEnum


class SeverityLevel(IntEnum):
    """Alert / anomaly severity classification."""

    INFO = 0
    WARNING = 1
    CRITICAL = 2

    @property
    def is_actionable(self) -> bool:
        """Whether this severity level should trigger automated remediation."""
        return self in (SeverityLevel.WARNING, SeverityLevel.CRITICAL)
