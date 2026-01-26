"""
Model Registry interface.

Abstraction for versioned ML model storage used by the MLOps module.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum, auto
from typing import Any


class ModelStatus(Enum):
    """Lifecycle status of a registered model."""

    STAGING = auto()
    PRODUCTION = auto()
    ARCHIVED = auto()


@dataclass(frozen=True, slots=True)
class ModelVersion:
    """Immutable record of a model version."""

    model_name: str
    version: str
    status: ModelStatus
    metrics: dict[str, float] = field(default_factory=dict)
    parameters: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    description: str = ""


class ModelRegistry(ABC):
    """Abstract model registry for versioned ML model management."""

    @abstractmethod
    async def register(self, model: ModelVersion) -> None:
        """Register a new model version."""

    @abstractmethod
    async def get_latest(self, model_name: str) -> ModelVersion | None:
        """Retrieve the latest version of a model."""

    @abstractmethod
    async def get_by_version(
        self, model_name: str, version: str
    ) -> ModelVersion | None:
        """Retrieve a specific model version."""

    @abstractmethod
    async def list_versions(self, model_name: str) -> list[ModelVersion]:
        """List all registered versions for a model."""

    @abstractmethod
    async def promote(self, model_name: str, version: str) -> None:
        """Promote a model version to production status."""

    @abstractmethod
    async def archive(self, model_name: str, version: str) -> None:
        """Archive a model version."""
