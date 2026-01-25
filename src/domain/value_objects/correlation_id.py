"""
Correlation ID value object.

Immutable, UUID-based identifier that traces a request or event
across distributed system boundaries for end-to-end observability.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class CorrelationId:
    """Immutable correlation identifier for distributed tracing."""

    value: str

    @classmethod
    def generate(cls) -> CorrelationId:
        """Create a new unique correlation ID."""
        return cls(value=str(uuid.uuid4()))

    @classmethod
    def from_string(cls, raw: str) -> CorrelationId:
        """Parse and validate an existing correlation ID string."""
        uuid.UUID(raw)  # Validate format — raises ValueError if invalid
        return cls(value=raw)

    def __str__(self) -> str:
        return self.value

    def __hash__(self) -> int:
        return hash(self.value)
