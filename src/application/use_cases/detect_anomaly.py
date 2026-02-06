"""
Detect Anomaly — Application Use Case.

Runs multiple anomaly detection strategies against metric streams.
If any strategy flags an anomaly, an alert is raised and
remediation may be triggered.
"""

from __future__ import annotations

import structlog
from dataclasses import dataclass

from src.domain.entities.alert import Alert
from src.domain.interfaces.anomaly_detector import AnomalyDetector, AnomalyResult
from src.domain.value_objects.severity_level import SeverityLevel

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class AnomalyDetectionResult:
    """Aggregated result from running all detectors."""

    is_anomaly: bool
    detector_results: list[AnomalyResult]
    alert: Alert | None
    max_severity: SeverityLevel


class DetectAnomalyUseCase:
    """
    Runs a pipeline of anomaly detection strategies (Strategy Pattern).

    Each detector independently analyses the data; if any flags an anomaly,
    the highest severity is selected and an alert is generated.
    """

    def __init__(self, detectors: list[AnomalyDetector]) -> None:
        if not detectors:
            raise ValueError("At least one AnomalyDetector must be provided")
        self._detectors = detectors

    def execute(self, metric_name: str, values: list[float]) -> AnomalyDetectionResult:
        """Run all detectors against the metric values."""
        results: list[AnomalyResult] = []
        max_severity = SeverityLevel.INFO

        for detector in self._detectors:
            try:
                result = detector.detect(values)
                results.append(result)
                if result.is_anomaly and result.severity > max_severity:
                    max_severity = result.severity
            except Exception as exc:
                logger.error(
                    "detector_failed",
                    detector=detector.name,
                    error=str(exc),
                )

        is_anomaly = any(r.is_anomaly for r in results)
        alert: Alert | None = None

        if is_anomaly:
            triggered_names = [r.detector_name for r in results if r.is_anomaly]
            alert = Alert(
                severity=max_severity,
                message=(
                    f"Anomaly detected in '{metric_name}' by: "
                    f"{', '.join(triggered_names)}. "
                    f"Latest value: {values[-1] if values else 'N/A'}"
                ),
                source=metric_name,
                metadata={
                    "detectors_triggered": ",".join(triggered_names),
                    "data_points": str(len(values)),
                },
            )
            logger.warning(
                "anomaly_detected",
                metric=metric_name,
                severity=max_severity.name,
                detectors=triggered_names,
                latest_value=values[-1] if values else None,
            )

        return AnomalyDetectionResult(
            is_anomaly=is_anomaly,
            detector_results=results,
            alert=alert,
            max_severity=max_severity,
        )
