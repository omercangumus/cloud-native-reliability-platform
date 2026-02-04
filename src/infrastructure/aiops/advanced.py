"""
Drift Detector — detects distribution shift over time.
Threshold Auto-Adjuster — adapts alert thresholds dynamically.
Log Clusterer — groups log lines by similarity.
"""

from __future__ import annotations

import math
import structlog
from collections import defaultdict

logger = structlog.get_logger(__name__)


class DriftDetector:
    """
    Distribution drift detector using Population Stability Index (PSI).

    Compares a reference distribution against a recent distribution.
    PSI > threshold indicates significant drift.

    PSI formula:
        PSI = Σ (p_i - q_i) * ln(p_i / q_i)
    where p = reference, q = current
    """

    def __init__(self, num_bins: int = 10, threshold: float = 0.2) -> None:
        self._num_bins = num_bins
        self._threshold = threshold
        self._reference: list[float] | None = None

    def set_reference(self, data: list[float]) -> None:
        """Set the reference (expected) distribution."""
        self._reference = list(data)

    def detect_drift(self, current: list[float]) -> tuple[bool, float]:
        """
        Compare current data against reference.

        Returns:
            (is_drift, psi_score)
        """
        if self._reference is None or len(self._reference) < self._num_bins:
            return False, 0.0
        if len(current) < self._num_bins:
            return False, 0.0

        ref_hist = self._histogram(self._reference)
        cur_hist = self._histogram(current)

        psi = 0.0
        for i in range(self._num_bins):
            p = max(ref_hist[i], 1e-10)
            q = max(cur_hist[i], 1e-10)
            psi += (p - q) * math.log(p / q)

        is_drift = psi > self._threshold
        if is_drift:
            logger.warning("drift_detected", psi=round(psi, 4), threshold=self._threshold)

        return is_drift, round(psi, 4)

    def _histogram(self, data: list[float]) -> list[float]:
        """Create a normalized histogram of the data."""
        if not data:
            return [1.0 / self._num_bins] * self._num_bins

        min_val, max_val = min(data), max(data)
        if min_val == max_val:
            result = [0.0] * self._num_bins
            result[0] = 1.0
            return result

        bin_width = (max_val - min_val) / self._num_bins
        counts = [0] * self._num_bins

        for v in data:
            idx = int((v - min_val) / bin_width)
            idx = min(idx, self._num_bins - 1)
            counts[idx] += 1

        total = sum(counts)
        return [c / total if total > 0 else 1.0 / self._num_bins for c in counts]


class ThresholdAdjuster:
    """
    Auto-adjusts alert thresholds based on recent metric data.

    Uses a percentile-based approach: the threshold is set to the
    p-th percentile of recent observations plus a margin.
    """

    def __init__(
        self,
        percentile: float = 99.0,
        margin_factor: float = 1.2,
        min_samples: int = 100,
    ) -> None:
        self._percentile = percentile
        self._margin = margin_factor
        self._min_samples = min_samples
        self._history: list[float] = []
        self._current_threshold: float | None = None

    def update(self, value: float) -> None:
        """Add a new observation."""
        self._history.append(value)
        if len(self._history) > 10_000:
            self._history = self._history[-5_000:]

    def compute_threshold(self) -> float | None:
        """Recompute the threshold from history."""
        if len(self._history) < self._min_samples:
            return self._current_threshold

        sorted_data = sorted(self._history)
        idx = int(self._percentile / 100.0 * (len(sorted_data) - 1))
        pct_value = sorted_data[idx]
        self._current_threshold = pct_value * self._margin
        return self._current_threshold

    @property
    def threshold(self) -> float | None:
        return self._current_threshold

    def reset(self) -> None:
        self._history.clear()
        self._current_threshold = None


class LogClusterer:
    """
    Basic algorithmic log clustering.

    Groups log lines by structural similarity using token-level
    comparison. Lines with ≥ similarity_threshold matching tokens
    are assigned to the same cluster.
    """

    def __init__(self, similarity_threshold: float = 0.6) -> None:
        self._threshold = similarity_threshold
        self._clusters: dict[int, list[str]] = defaultdict(list)
        self._centroids: dict[int, list[str]] = {}
        self._next_id = 0

    def add_log(self, log_line: str) -> int:
        """
        Add a log line and return its cluster ID.
        Creates a new cluster if no existing one matches.
        """
        tokens = self._tokenize(log_line)

        best_cluster = -1
        best_score = 0.0

        for cid, centroid in self._centroids.items():
            score = self._similarity(tokens, centroid)
            if score > best_score:
                best_score = score
                best_cluster = cid

        if best_score >= self._threshold and best_cluster >= 0:
            self._clusters[best_cluster].append(log_line)
            return best_cluster

        # New cluster
        cluster_id = self._next_id
        self._next_id += 1
        self._clusters[cluster_id].append(log_line)
        self._centroids[cluster_id] = tokens
        return cluster_id

    def get_clusters(self) -> dict[int, list[str]]:
        return dict(self._clusters)

    @property
    def cluster_count(self) -> int:
        return len(self._clusters)

    @staticmethod
    def _tokenize(line: str) -> list[str]:
        """Split line into tokens, replacing numeric values with <NUM>."""
        tokens: list[str] = []
        for word in line.split():
            if word.replace(".", "").replace("-", "").isdigit():
                tokens.append("<NUM>")
            else:
                tokens.append(word.lower())
        return tokens

    @staticmethod
    def _similarity(a: list[str], b: list[str]) -> float:
        """Jaccard similarity between two token lists."""
        if not a and not b:
            return 1.0
        set_a, set_b = set(a), set(b)
        intersection = len(set_a & set_b)
        union = len(set_a | set_b)
        return intersection / union if union > 0 else 0.0

    def reset(self) -> None:
        self._clusters.clear()
        self._centroids.clear()
        self._next_id = 0
