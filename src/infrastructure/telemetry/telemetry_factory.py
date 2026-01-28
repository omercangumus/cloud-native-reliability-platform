"""
Telemetry Stream Factory — Factory Pattern.

Creates telemetry streams by type (CPU, Memory, Network, Disk, Custom).
Each stream type has different value ranges, noise profiles, and
fault injection characteristics.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any


class StreamType(Enum):
    """Supported telemetry stream types."""

    CPU = auto()
    MEMORY = auto()
    NETWORK = auto()
    DISK = auto()
    CUSTOM = auto()


@dataclass(frozen=True, slots=True)
class StreamConfig:
    """Configuration for a single telemetry stream."""

    stream_type: StreamType
    source_id: str
    metric_name: str
    base_value: float
    noise_amplitude: float
    min_value: float
    max_value: float
    frequency_ms: int
    packet_loss_rate: float = 0.01
    fault_injection_rate: float = 0.005
    metadata: dict[str, Any] | None = None


class TelemetryStreamFactory:
    """
    Factory Pattern implementation for creating telemetry stream configurations.

    Each stream type has sensible defaults that simulate realistic
    infrastructure metrics.
    """

    _DEFAULTS: dict[StreamType, dict[str, Any]] = {
        StreamType.CPU: {
            "metric_name": "cpu_usage_percent",
            "base_value": 45.0,
            "noise_amplitude": 15.0,
            "min_value": 0.0,
            "max_value": 100.0,
        },
        StreamType.MEMORY: {
            "metric_name": "memory_usage_percent",
            "base_value": 62.0,
            "noise_amplitude": 8.0,
            "min_value": 0.0,
            "max_value": 100.0,
        },
        StreamType.NETWORK: {
            "metric_name": "network_throughput_mbps",
            "base_value": 500.0,
            "noise_amplitude": 150.0,
            "min_value": 0.0,
            "max_value": 10000.0,
        },
        StreamType.DISK: {
            "metric_name": "disk_io_ops",
            "base_value": 1200.0,
            "noise_amplitude": 400.0,
            "min_value": 0.0,
            "max_value": 50000.0,
        },
        StreamType.CUSTOM: {
            "metric_name": "custom_metric",
            "base_value": 50.0,
            "noise_amplitude": 10.0,
            "min_value": 0.0,
            "max_value": 1000.0,
        },
    }

    @classmethod
    def create(
        cls,
        stream_type: StreamType,
        source_id: str,
        frequency_ms: int = 100,
        **overrides: Any,
    ) -> StreamConfig:
        """Create a stream configuration with type-specific defaults."""
        defaults = dict(cls._DEFAULTS[stream_type])
        defaults.update(overrides)

        return StreamConfig(
            stream_type=stream_type,
            source_id=source_id,
            frequency_ms=frequency_ms,
            **defaults,
        )

    @classmethod
    def create_batch(
        cls,
        stream_type: StreamType,
        count: int,
        prefix: str = "node",
        frequency_ms: int = 100,
    ) -> list[StreamConfig]:
        """Create multiple stream configs with unique source IDs."""
        return [
            cls.create(stream_type, f"{prefix}-{i:04d}", frequency_ms)
            for i in range(count)
        ]

    @classmethod
    def create_mixed_fleet(
        cls, nodes: int = 250, frequency_ms: int = 100
    ) -> list[StreamConfig]:
        """
        Create a realistic mixed fleet: each node emits CPU, Memory,
        Network, and Disk streams → 4× node count = 1000+ streams.
        """
        configs: list[StreamConfig] = []
        for i in range(nodes):
            node_id = f"node-{i:04d}"
            for stype in [StreamType.CPU, StreamType.MEMORY, StreamType.NETWORK, StreamType.DISK]:
                configs.append(cls.create(stype, node_id, frequency_ms))
        return configs
