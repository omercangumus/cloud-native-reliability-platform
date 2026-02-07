"""
Retrain Model — Application Use Case (MLOps).

Simulates triggering a model retraining workflow when
data drift is detected. Manages cooldown to prevent spamming.
"""

from __future__ import annotations

import structlog
import time

from src.domain.interfaces.model_registry import ModelRegistry, ModelVersion, ModelStatus

logger = structlog.get_logger(__name__)


class RetrainModelUseCase:
    """
    Triggers model retraining when drift exceeds threshold.

    Enforces a cooldown period between retraining requests to
    prevent excessive resource consumption.
    """

    def __init__(
        self,
        model_registry: ModelRegistry,
        cooldown_seconds: int = 3600,
    ) -> None:
        self._registry = model_registry
        self._cooldown = cooldown_seconds
        self._last_retrain: dict[str, float] = {}

    async def execute(
        self, model_name: str, drift_score: float, threshold: float
    ) -> ModelVersion | None:
        """
        Check drift and trigger retraining if needed.

        Returns:
            New ModelVersion if retraining was triggered; None otherwise.
        """
        if drift_score < threshold:
            logger.debug(
                "drift_below_threshold",
                model=model_name,
                drift=drift_score,
                threshold=threshold,
            )
            return None

        # Cooldown check
        now = time.monotonic()
        last = self._last_retrain.get(model_name, 0.0)
        if now - last < self._cooldown:
            remaining = self._cooldown - (now - last)
            logger.info(
                "retrain_cooldown_active",
                model=model_name,
                remaining_seconds=round(remaining),
            )
            return None

        # Simulate retraining
        latest = await self._registry.get_latest(model_name)
        next_version = self._next_version(latest)

        new_model = ModelVersion(
            model_name=model_name,
            version=next_version,
            status=ModelStatus.STAGING,
            metrics={"drift_score_at_trigger": drift_score},
            description=f"Auto-retrained due to drift score {drift_score:.4f}",
        )

        await self._registry.register(new_model)
        self._last_retrain[model_name] = now

        logger.info(
            "model_retrain_triggered",
            model=model_name,
            version=next_version,
            drift=drift_score,
        )
        return new_model

    @staticmethod
    def _next_version(current: ModelVersion | None) -> str:
        if current is None:
            return "1.0.0"
        parts = current.version.split(".")
        try:
            major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
            return f"{major}.{minor}.{patch + 1}"
        except (IndexError, ValueError):
            return "1.0.0"
