"""
Configuration Manager — Singleton Pattern.

Thread-safe singleton that loads all application settings from environment
variables or .env files using Pydantic BaseSettings. Provides a single
source of truth for configuration across the entire application.
"""

from __future__ import annotations

import threading
from typing import ClassVar

from pydantic import Field
from pydantic_settings import BaseSettings


class _AppSettings(BaseSettings):
    """Immutable application settings loaded from environment."""

    model_config = {"env_prefix": "PLATFORM_", "env_file": ".env", "extra": "ignore"}

    # ── Application ──────────────────────────────────────────────────
    app_name: str = "Cloud-Native Reliability Platform"
    app_version: str = "1.0.0"
    debug: bool = False
    log_level: str = "INFO"

    # ── Server ───────────────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 4

    # ── Telemetry Engine ─────────────────────────────────────────────
    telemetry_stream_count: int = 1000
    telemetry_frequency_ms: int = 100
    telemetry_packet_loss_rate: float = Field(default=0.01, ge=0.0, le=1.0)
    telemetry_noise_factor: float = Field(default=0.05, ge=0.0, le=1.0)
    telemetry_fault_injection_rate: float = Field(default=0.005, ge=0.0, le=1.0)

    # ── Processing Engine ────────────────────────────────────────────
    processing_batch_size: int = 256
    processing_timeout_seconds: float = 5.0
    dead_letter_max_retries: int = 3
    backpressure_threshold: int = 10_000

    # ── Rate Limiting ────────────────────────────────────────────────
    rate_limit_tokens_per_second: float = 5000.0
    rate_limit_bucket_capacity: int = 10_000

    # ── Circuit Breaker ──────────────────────────────────────────────
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_recovery_timeout_seconds: float = 30.0
    circuit_breaker_half_open_max_calls: int = 3

    # ── SLO/SRE ──────────────────────────────────────────────────────
    slo_availability_target: float = Field(default=0.999, ge=0.0, le=1.0)
    slo_latency_p99_ms: float = 200.0
    slo_error_rate_threshold: float = Field(default=0.001, ge=0.0, le=1.0)
    slo_window_hours: int = 720  # 30 days

    # ── Anomaly Detection ────────────────────────────────────────────
    anomaly_zscore_threshold: float = 3.0
    anomaly_moving_avg_window: int = 50
    anomaly_variance_window: int = 100
    anomaly_drift_sensitivity: float = 0.1

    # ── Redis ────────────────────────────────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    redis_max_connections: int = 20

    # ── MLOps ────────────────────────────────────────────────────────
    model_drift_threshold: float = 0.15
    model_retrain_cooldown_seconds: int = 3600

    # ── Chaos Mode ───────────────────────────────────────────────────
    chaos_enabled: bool = False
    chaos_failure_probability: float = Field(default=0.05, ge=0.0, le=1.0)


class ConfigurationManager:
    """
    Thread-safe Singleton configuration manager.

    Uses double-checked locking to ensure that only one instance
    of the settings is ever created, even in multi-threaded contexts.

    Usage:
        config = ConfigurationManager.get_settings()
        print(config.app_name)
    """

    _instance: ClassVar[_AppSettings | None] = None
    _lock: ClassVar[threading.Lock] = threading.Lock()

    def __init__(self) -> None:
        raise RuntimeError("Use ConfigurationManager.get_settings() instead of instantiation.")

    @classmethod
    def get_settings(cls) -> _AppSettings:
        """Return the singleton settings instance (lazy, thread-safe)."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = _AppSettings()
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """Reset singleton — intended for testing only."""
        with cls._lock:
            cls._instance = None
