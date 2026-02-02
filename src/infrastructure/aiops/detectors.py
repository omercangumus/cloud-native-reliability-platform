"""
Z-Score Anomaly Detector — Strategy Pattern implementation.

Detects anomalies by computing how many standard deviations
the latest observation deviates from the historical mean.
"""

from __future__ import annotations

import math

from src.domain.interfaces.anomaly_detector import AnomalyDetector, AnomalyResult
from src.domain.value_objects.severity_level import SeverityLevel


class ZScoreDetector(AnomalyDetector):
    """
    Z-Score based anomaly detection.

    An observation with |z-score| > threshold is flagged anomalous.
    Severity scales with z-score magnitude:
        |z| > threshold     → WARNING
        |z| > threshold * 2 → CRITICAL
    """

    def __init__(self, threshold: float = 3.0) -> None:
        self._threshold = threshold

    @property
    def name(self) -> str:
        return "ZScoreDetector"

    def detect(self, values: list[float]) -> AnomalyResult:
        if len(values) < 10:
            return AnomalyResult(is_anomaly=False, score=0.0, detector_name=self.name)

        # Compute mean and std from all values except the last (candidate)
        history = values[:-1]
        candidate = values[-1]

        mean = sum(history) / len(history)
        variance = sum((x - mean) ** 2 for x in history) / len(history)
        std = math.sqrt(variance) if variance > 0 else 0.0

        if std == 0:
            return AnomalyResult(is_anomaly=False, score=0.0, detector_name=self.name)

        z_score = abs(candidate - mean) / std
        is_anomaly = z_score > self._threshold

        severity = SeverityLevel.INFO
        if is_anomaly:
            severity = (
                SeverityLevel.CRITICAL
                if z_score > self._threshold * 2
                else SeverityLevel.WARNING
            )

        return AnomalyResult(
            is_anomaly=is_anomaly,
            score=round(z_score, 4),
            severity=severity,
            detector_name=self.name,
            message=f"Z-score: {z_score:.4f} (threshold: {self._threshold})",
        )

    def reset(self) -> None:
        pass  # Stateless detector


class MovingAverageDetector(AnomalyDetector):
    """
    Exponential Moving Average anomaly detection.

    Flags when the candidate deviates from the EMA by more
    than a specified multiple of the running standard deviation.
    """

    def __init__(self, window: int = 50, deviation_factor: float = 2.5) -> None:
        self._window = window
        self._deviation_factor = deviation_factor

    @property
    def name(self) -> str:
        return "MovingAverageDetector"

    def detect(self, values: list[float]) -> AnomalyResult:
        if len(values) < self._window:
            return AnomalyResult(is_anomaly=False, score=0.0, detector_name=self.name)

        window_data = values[-self._window:]
        candidate = values[-1]

        # Exponential moving average
        alpha = 2.0 / (self._window + 1)
        ema = window_data[0]
        for v in window_data[1:-1]:
            ema = alpha * v + (1 - alpha) * ema

        residuals = [abs(v - ema) for v in window_data[:-1]]
        avg_residual = sum(residuals) / len(residuals) if residuals else 0.0

        deviation = abs(candidate - ema)
        threshold = avg_residual * self._deviation_factor

        is_anomaly = deviation > threshold if threshold > 0 else False
        score = deviation / threshold if threshold > 0 else 0.0

        severity = SeverityLevel.INFO
        if is_anomaly:
            severity = (
                SeverityLevel.CRITICAL if score > 3.0 else SeverityLevel.WARNING
            )

        return AnomalyResult(
            is_anomaly=is_anomaly,
            score=round(score, 4),
            severity=severity,
            detector_name=self.name,
            message=f"Deviation: {deviation:.4f}, EMA: {ema:.4f}",
        )

    def reset(self) -> None:
        pass


class SlidingWindowVarianceDetector(AnomalyDetector):
    """
    Detects anomalies via sudden variance spikes within a sliding window.

    Compares the variance of the most recent sub-window against the
    variance of the historical window. A significant ratio indicates instability.
    """

    def __init__(self, window: int = 100, sub_window: int = 10, spike_ratio: float = 3.0) -> None:
        self._window = window
        self._sub_window = sub_window
        self._spike_ratio = spike_ratio

    @property
    def name(self) -> str:
        return "SlidingWindowVarianceDetector"

    def detect(self, values: list[float]) -> AnomalyResult:
        if len(values) < self._window:
            return AnomalyResult(is_anomaly=False, score=0.0, detector_name=self.name)

        full_window = values[-self._window:]
        recent = values[-self._sub_window:]

        hist_var = self._variance(full_window)
        recent_var = self._variance(recent)

        if hist_var == 0:
            return AnomalyResult(is_anomaly=False, score=0.0, detector_name=self.name)

        ratio = recent_var / hist_var
        is_anomaly = ratio > self._spike_ratio

        severity = SeverityLevel.INFO
        if is_anomaly:
            severity = (
                SeverityLevel.CRITICAL if ratio > self._spike_ratio * 2 else SeverityLevel.WARNING
            )

        return AnomalyResult(
            is_anomaly=is_anomaly,
            score=round(ratio, 4),
            severity=severity,
            detector_name=self.name,
            message=f"Variance ratio: {ratio:.4f} (threshold: {self._spike_ratio})",
        )

    @staticmethod
    def _variance(data: list[float]) -> float:
        if len(data) < 2:
            return 0.0
        mean = sum(data) / len(data)
        return sum((x - mean) ** 2 for x in data) / (len(data) - 1)

    def reset(self) -> None:
        pass
