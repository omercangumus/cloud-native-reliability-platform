"""
Event Priority value object.

Defines the priority levels for telemetry events, used for
priority-queue ordering in the processing pipeline.
"""

from __future__ import annotations

from enum import IntEnum


class EventPriority(IntEnum):
    """
    Priority levels for telemetry events.

    Lower numeric value = higher priority (for min-heap ordering).
    """

    CRITICAL = 0
    HIGH = 1
    MEDIUM = 2
    LOW = 3

    @property
    def label(self) -> str:
        return self.name.capitalize()

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, EventPriority):
            return NotImplemented
        return self.value < other.value
