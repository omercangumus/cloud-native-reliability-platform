"""
MLOps Infrastructure — Model Registry, Drift Monitor, Auto-Retrain.

Provides in-memory implementations for model versioning, drift
monitoring, and automatic retraining triggers.
"""

from __future__ import annotations

import structlog
import time
from collections import defaultdict

from src.domain.interfaces.model_registry import ModelRegistry, ModelStatus, ModelVersion

logger = structlog.get_logger(__name__)


class InMemoryModelRegistry(ModelRegistry):
    """In-memory model registry with version management."""

    def __init__(self) -> None:
        self._store: dict[str, list[ModelVersion]] = defaultdict(list)

    async def register(self, model: ModelVersion) -> None:
        self._store[model.model_name].append(model)
        logger.info(
            "model_registered",
            name=model.model_name,
            version=model.version,
            status=model.status.name,
        )

    async def get_latest(self, model_name: str) -> ModelVersion | None:
        versions = self._store.get(model_name, [])
        return versions[-1] if versions else None

    async def get_by_version(
        self, model_name: str, version: str
    ) -> ModelVersion | None:
        for v in self._store.get(model_name, []):
            if v.version == version:
                return v
        return None

    async def list_versions(self, model_name: str) -> list[ModelVersion]:
        return list(self._store.get(model_name, []))

    async def promote(self, model_name: str, version: str) -> None:
        model = await self.get_by_version(model_name, version)
        if model is None:
            raise ValueError(f"Model {model_name}:{version} not found")
        # Since ModelVersion is frozen, we replace it
        versions = self._store[model_name]
        for i, v in enumerate(versions):
            if v.version == version:
                versions[i] = ModelVersion(
                    model_name=v.model_name,
                    version=v.version,
                    status=ModelStatus.PRODUCTION,
                    metrics=v.metrics,
                    parameters=v.parameters,
                    created_at=v.created_at,
                    description=v.description,
                )
                break
        logger.info("model_promoted", name=model_name, version=version)

    async def archive(self, model_name: str, version: str) -> None:
        versions = self._store.get(model_name, [])
        for i, v in enumerate(versions):
            if v.version == version:
                versions[i] = ModelVersion(
                    model_name=v.model_name,
                    version=v.version,
                    status=ModelStatus.ARCHIVED,
                    metrics=v.metrics,
                    parameters=v.parameters,
                    created_at=v.created_at,
                    description=v.description,
                )
                break


class DriftMonitor:
    """
    Monitors model prediction accuracy over time.

    Tracks prediction errors and computes drift score as the
    ratio of recent error rate to baseline error rate.
    """

    def __init__(self, baseline_error: float = 0.05, window_size: int = 1000) -> None:
        self._baseline = baseline_error
        self._window_size = window_size
        self._errors: list[float] = []

    def record_prediction(self, actual: float, predicted: float) -> None:
        """Record a prediction error."""
        error = abs(actual - predicted)
        self._errors.append(error)
        if len(self._errors) > self._window_size:
            self._errors = self._errors[-self._window_size:]

    @property
    def drift_score(self) -> float:
        """Current drift score (ratio of recent error to baseline)."""
        if not self._errors or self._baseline == 0:
            return 0.0
        avg_error = sum(self._errors) / len(self._errors)
        return avg_error / self._baseline

    def is_drifting(self, threshold: float = 1.5) -> bool:
        """Check if drift exceeds the threshold."""
        return self.drift_score > threshold

    def reset(self) -> None:
        self._errors.clear()


class AutoRetrainTrigger:
    """
    Monitors drift and triggers retraining with cooldown enforcement.
    """

    def __init__(
        self,
        drift_monitor: DriftMonitor,
        threshold: float = 1.5,
        cooldown_seconds: int = 3600,
    ) -> None:
        self._monitor = drift_monitor
        self._threshold = threshold
        self._cooldown = cooldown_seconds
        self._last_trigger: float = 0.0

    def should_retrain(self) -> bool:
        """Check if retraining should be triggered."""
        if not self._monitor.is_drifting(self._threshold):
            return False
        now = time.monotonic()
        if now - self._last_trigger < self._cooldown:
            return False
        return True

    def mark_triggered(self) -> None:
        """Mark that retraining was triggered."""
        self._last_trigger = time.monotonic()

    @property
    def drift_score(self) -> float:
        return self._monitor.drift_score
